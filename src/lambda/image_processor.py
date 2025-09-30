import json
import boto3
import os
import io
from datetime import datetime
from PIL import Image, ImageOps
import logging

# Configure logging
logger = logging.getLogger()
logger.setLevel(getattr(logging, os.environ.get('LOG_LEVEL', 'INFO')))

# Initialize AWS clients
s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

# Environment variables
PROCESSED_BUCKET = os.environ.get('PROCESSED_BUCKET')
DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE')

def lambda_handler(event, context):
    """Main Lambda handler for image processing"""
    try:
        logger.info(f"Received event: {json.dumps(event)}")
        
        for record in event['Records']:
            process_image_record(record)
        
        return {
            'statusCode': 200,
            'body': json.dumps({'message': 'Images processed successfully'})
        }
        
    except Exception as e:
        logger.error(f"Error in lambda_handler: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def process_image_record(record):
    """Process a single S3 record"""
    try:
        bucket_name = record['s3']['bucket']['name']
        object_key = record['s3']['object']['key']
        
        logger.info(f"Processing {object_key} from bucket {bucket_name}")
        
        if not object_key.startswith('uploads/'):
            logger.info(f"Skipping {object_key} - not in uploads folder")
            return
        
        # Extract job information
        path_parts = object_key.split('/')
        if len(path_parts) < 4:
            logger.error(f"Invalid object key format: {object_key}")
            return
            
        user_id = path_parts[1]
        job_id = path_parts[2]
        filename = path_parts[3]
        
        # Update job status to processing
        update_job_status(job_id, user_id, 'processing', {
            'message': 'Starting image processing',
            'original_file': object_key
        })
        
        # Download and process image
        image_data = download_image_from_s3(bucket_name, object_key)
        processed_images = process_image(image_data, filename)
        upload_results = upload_processed_images(processed_images, user_id, job_id, filename)
        
        # Update job status to completed
        update_job_status(job_id, user_id, 'completed', {
            'message': 'Image processing completed successfully',
            'original_file': object_key,
            'processed_files': upload_results,
            'processing_time': datetime.now().isoformat()
        })
        
        logger.info(f"Successfully processed {object_key}")
        
    except Exception as e:
        logger.error(f"Error processing record: {str(e)}")
        if 'job_id' in locals() and 'user_id' in locals():
            update_job_status(job_id, user_id, 'failed', {
                'message': f'Processing failed: {str(e)}',
                'error_time': datetime.now().isoformat()
            })
        raise

def download_image_from_s3(bucket_name, object_key):
    """Download image from S3"""
    try:
        response = s3_client.get_object(Bucket=bucket_name, Key=object_key)
        return response['Body'].read()
    except Exception as e:
        logger.error(f"Error downloading image: {str(e)}")
        raise

def process_image(image_data, filename):
    """Process image into multiple sizes"""
    try:
        original_image = Image.open(io.BytesIO(image_data))
        original_image = ImageOps.exif_transpose(original_image)
        
        if original_image.mode in ('RGBA', 'LA', 'P'):
            original_image = original_image.convert('RGB')
        
        processed_images = {}
        original_width, original_height = original_image.size
        
        # Define image variants
        variants = {
            'thumbnail': (150, 150),
            'small': (400, 400),
            'medium': (800, 800),
            'large': (1200, 1200)
        }
        
        for variant_name, max_size in variants.items():
            variant_image = original_image.copy()
            variant_image.thumbnail(max_size, Image.Resampling.LANCZOS)
            
            img_byte_arr = io.BytesIO()
            
            if variant_name == 'thumbnail':
                variant_image.save(img_byte_arr, format='JPEG', quality=80, optimize=True)
            elif variant_name in ['small', 'medium']:
                variant_image.save(img_byte_arr, format='JPEG', quality=85, optimize=True)
            else:
                variant_image.save(img_byte_arr, format='JPEG', quality=90, optimize=True)
            
            processed_images[variant_name] = {
                'data': img_byte_arr.getvalue(),
                'width': variant_image.size[0],
                'height': variant_image.size[1],
                'format': 'JPEG'
            }
        
        # Optimized original
        original_optimized = original_image.copy()
        img_byte_arr = io.BytesIO()
        original_optimized.save(img_byte_arr, format='JPEG', quality=92, optimize=True)
        
        processed_images['original'] = {
            'data': img_byte_arr.getvalue(),
            'width': original_width,
            'height': original_height,
            'format': 'JPEG'
        }
        
        logger.info(f"Successfully processed image into {len(processed_images)} variants")
        return processed_images
        
    except Exception as e:
        logger.error(f"Error processing image: {str(e)}")
        raise

def upload_processed_images(processed_images, user_id, job_id, original_filename):
    """Upload processed images to S3"""
    try:
        upload_results = {}
        base_filename = os.path.splitext(original_filename)[0]
        
        for variant_name, image_info in processed_images.items():
            s3_key = f"processed/{user_id}/{job_id}/{variant_name}/{base_filename}.jpg"
            
            s3_client.put_object(
                Bucket=PROCESSED_BUCKET,
                Key=s3_key,
                Body=image_info['data'],
                ContentType='image/jpeg',
                Metadata={
                    'user_id': user_id,
                    'job_id': job_id,
                    'variant': variant_name,
                    'width': str(image_info['width']),
                    'height': str(image_info['height']),
                    'format': image_info['format']
                }
            )
            
            upload_results[variant_name] = {
                'bucket': PROCESSED_BUCKET,
                'key': s3_key,
                'size': len(image_info['data']),
                'width': image_info['width'],
                'height': image_info['height'],
                'url': f"https://{PROCESSED_BUCKET}.s3.amazonaws.com/{s3_key}"
            }
            
            logger.info(f"Uploaded {variant_name} variant: {s3_key}")
        
        return upload_results
        
    except Exception as e:
        logger.error(f"Error uploading processed images: {str(e)}")
        raise

def update_job_status(job_id, user_id, status, details=None):
    """Update job status in DynamoDB"""
    try:
        if not DYNAMODB_TABLE:
            logger.warning("DynamoDB table not configured")
            return
            
        table = dynamodb.Table(DYNAMODB_TABLE)
        
        update_expression = "SET job_status = :status, updated_at = :timestamp"
        expression_values = {
            ':status': status,
            ':timestamp': datetime.now().isoformat()
        }
        
        if details:
            update_expression += ", details = :details"
            expression_values[':details'] = details
        
        table.update_item(
            Key={
                'job_id': job_id,
                'user_id': user_id
            },
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_values
        )
        
        logger.info(f"Updated job {job_id} status to {status}")
        
    except Exception as e:
        logger.error(f"Error updating job status: {str(e)}")