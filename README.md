# Serverless Image Processing Pipeline

A cloud-based image processing system built with AWS serverless technologies for automatic image optimization and multi-size generation.

## Architecture

### AWS Services Used
- **AWS Lambda** - Serverless compute for image processing
- **Amazon S3** - Object storage for source and processed images
- **Amazon DynamoDB** - NoSQL database for job tracking
- **API Gateway** - RESTful API endpoints
- **CloudFormation/SAM** - Infrastructure as Code
- **IAM** - Security and access management

### System Flow
1. Client requests upload URL via API Gateway
2. Lambda generates presigned S3 URL and creates job record in DynamoDB
3. Client uploads image directly to S3
4. S3 event triggers image processing Lambda function
5. Lambda processes image into multiple sizes (thumbnail, small, medium, large)
6. Processed images stored in separate S3 bucket
7. Job status updated in DynamoDB with results

## Features
- Automatic generation of 5 image variants with different sizes
- RESTful API for upload and status checking
- Real-time job status tracking
- Optimized image compression
- EXIF orientation handling
- Format conversion support (JPEG, PNG, WebP)

## Deployment Screenshots

### CloudFormation Stack
[View CloudFormation Stack Screenshot](docs/screenshots/screenshots/cloudformation-stack.png)

### Lambda Functions
[View Lambda Functions Screenshot](docs/screenshots/screenshots/lambda-functions.png)

### S3 Buckets
[View S3 Buckets Screenshot](docs/screenshots/screenshots/s3-buckets.png)

### DynamoDB Table
[View DynamoDB Table Screenshot](docs/screenshots/screenshots/dynamodb-table.png)

## Technical Implementation

### Image Processing
- **Library**: Pillow (Python Imaging Library)
- **Variants Generated**:
  - Thumbnail: 150x150px, 80% quality
  - Small: 400x400px, 85% quality
  - Medium: 800x800px, 85% quality
  - Large: 1200x1200px, 90% quality
  - Original: Optimized, 92% quality

### API Endpoints
- `POST /upload` - Request presigned URL for image upload
- `GET /jobs/{job_id}` - Check processing status
- `GET /jobs?user_id={id}` - List user's jobs

### Cost Optimization
- Serverless architecture - pay only for usage
- S3 lifecycle policies for automatic cleanup
- DynamoDB on-demand pricing
- Operates entirely within AWS Free Tier for development

## Deployment

### Prerequisites
- AWS Account
- AWS CLI configured
- SAM CLI installed
- Python 3.12

### Deploy Steps
```bash
sam build
sam deploy --guided
