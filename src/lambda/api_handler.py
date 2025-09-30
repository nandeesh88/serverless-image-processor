import json
import boto3
import os
import base64
import uuid
from datetime import datetime

s3 = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')

SOURCE_BUCKET = os.environ['SOURCE_BUCKET']
DYNAMODB_TABLE = os.environ['DYNAMODB_TABLE']

table = dynamodb.Table(DYNAMODB_TABLE)

def lambda_handler(event, context):
    """
    Handles both POST /upload and GET /jobs/{job_id} requests
    """
    http_method = event.get('httpMethod', '')
    
    # Handle GET request - Check job status
    if http_method == 'GET':
        return handle_get_job_status(event)
    
    # Handle POST request - Upload image
    elif http_method == 'POST':
        return handle_upload(event)
    
    # Unsupported method
    else:
        return {
            'statusCode': 405,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': 'Method not allowed'})
        }

def handle_get_job_status(event):
    """
    GET /jobs/{job_id}?user_id=xxx
    Returns the status of a processing job
    """
    try:
        # Extract job_id from path parameters
        path_parameters = event.get('pathParameters', {})
        job_id = path_parameters.get('job_id')
        
        # Extract user_id from query parameters
        query_parameters = event.get('queryStringParameters', {})
        user_id = query_parameters.get('user_id') if query_parameters else None
        
        if not job_id:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'job_id is required'})
            }
        
        if not user_id:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'user_id query parameter is required'})
            }
        
        # Query DynamoDB
        response = table.get_item(
            Key={
                'job_id': job_id,
                'user_id': user_id
            }
        )
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Job not found'})
            }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response['Item'], default=str)
        }
        
    except Exception as e:
        print(f"Error retrieving job status: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': f'Internal server error: {str(e)}'})
        }

def handle_upload(event):
    """
    POST /upload
    Handles image upload
    """
    try:
        body = json.loads(event['body'])
        
        if 'image' not in body or 'filename' not in body:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Missing image or filename'})
            }
        
        image_data = base64.b64decode(body['image'])
        filename = body['filename']
        user_id = body.get('user_id', 'anonymous')
        
        job_id = str(uuid.uuid4())
        s3_key = f"{job_id}/{filename}"
        
        s3.put_object(
            Bucket=SOURCE_BUCKET,
            Key=s3_key,
            Body=image_data,
            ContentType='image/jpeg'
        )
        
        table.put_item(
            Item={
                'job_id': job_id,
                'user_id': user_id,
                'status': 'pending',
                'filename': filename,
                's3_key': s3_key,
                'created_at': datetime.utcnow().isoformat()
            }
        )
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'message': 'Upload successful',
                'job_id': job_id,
                'user_id': user_id,
                's3_key': s3_key
            })
        }
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }