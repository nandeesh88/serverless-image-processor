#!/bin/bash
echo "🚀 Starting deployment..."
echo "Validating SAM template..."
sam validate

if [ $? -eq 0 ]; then
    echo "✅ Template is valid"
    echo "Building SAM application..."
    sam build
    
    if [ $? -eq 0 ]; then
        echo "✅ Build successful"
        echo "Deploying..."
        sam deploy --guided
    else
        echo "❌ Build failed"
        exit 1
    fi
else
    echo "❌ Template validation failed"
    exit 1
fi

echo "🎉 Deployment script completed!"