"""
Data Upload Router
Handles CSV file uploads for grid simulation data
"""

from fastapi import APIRouter, HTTPException, File, UploadFile, Form, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, List, Dict, Any
import csv
import json
import io
from datetime import datetime
import uuid

router = APIRouter()
security = HTTPBearer()

# In-memory storage for demo (use database in production)
uploads_storage = {}

# Supported data types for energy grid
DATA_TYPES = ['demand', 'renewable', 'carbon', 'grid_metrics', 'weather']

def parse_csv_to_json(file_content: str) -> List[Dict[str, Any]]:
    """
    Parse CSV file content to JSON array

    Args:
        file_content: CSV file content as string

    Returns:
        List of dictionaries representing CSV rows
    """
    csv_file = io.StringIO(file_content)
    reader = csv.DictReader(csv_file)
    data = []

    for row in reader:
        # Convert values to appropriate types
        parsed_row = {}
        for key, value in row.items():
            # Try to convert to number if possible
            if value:
                try:
                    # Try integer first
                    if '.' not in value:
                        parsed_row[key] = int(value)
                    else:
                        parsed_row[key] = float(value)
                except ValueError:
                    # Keep as string
                    parsed_row[key] = value
            else:
                parsed_row[key] = None
        data.append(parsed_row)

    return data

def infer_data_type_from_headers(headers: List[str]) -> Optional[str]:
    """
    Infer data type from CSV column headers

    Args:
        headers: List of column names

    Returns:
        Data type or None
    """
    headers_lower = [h.lower() for h in headers]

    # Demand keywords
    if any(keyword in ' '.join(headers_lower) for keyword in
           ['demand', 'load', 'consumption', 'usage']):
        return 'demand'

    # Renewable keywords
    if any(keyword in ' '.join(headers_lower) for keyword in
           ['renewable', 'solar', 'wind', 'generation', 'capacity']):
        return 'renewable'

    # Carbon keywords
    if any(keyword in ' '.join(headers_lower) for keyword in
           ['carbon', 'emission', 'co2', 'intensity']):
        return 'carbon'

    # Grid metrics keywords
    if any(keyword in ' '.join(headers_lower) for keyword in
           ['voltage', 'frequency', 'power', 'grid', 'transmission']):
        return 'grid_metrics'

    # Weather keywords
    if any(keyword in ' '.join(headers_lower) for keyword in
           ['temperature', 'weather', 'humidity', 'wind_speed', 'irradiance']):
        return 'weather'

    return None

@router.post("/csv")
async def upload_csv(
    file: UploadFile = File(...),
    data_type: Optional[str] = Form(None),
):
    """
    Upload CSV file for grid simulation data

    - **file**: CSV file to upload
    - **data_type**: Optional data type (auto-detected if not provided)
    """
    # Validate file type
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported"
        )

    try:
        # Read file content
        content = await file.read()
        file_content = content.decode('utf-8')

        # Parse CSV
        data = parse_csv_to_json(file_content)

        if not data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty or invalid"
            )

        # Infer data type if not provided
        if not data_type:
            headers = list(data[0].keys())
            data_type = infer_data_type_from_headers(headers)

        # Validate data type
        if data_type and data_type not in DATA_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid data type. Must be one of: {', '.join(DATA_TYPES)}"
            )

        # Generate upload ID
        upload_id = str(uuid.uuid4())

        # Store in memory
        upload_record = {
            'id': upload_id,
            'filename': file.filename,
            'file_type': 'csv',
            'size_bytes': len(content),
            'data_type': data_type,
            'data': data,
            'metadata': {
                "rows": len(data),
                "columns": list(data[0].keys()) if data else [],
                "auto_detected_type": data_type
            },
            'created_at': datetime.now()
        }

        uploads_storage[upload_id] = upload_record

        return {
            "id": upload_id,
            "filename": file.filename,
            "rows": len(data),
            "columns": list(data[0].keys()) if data else [],
            "data_type": data_type,
            "size_bytes": len(content),
            "created_at": upload_record['created_at'].isoformat(),
            "message": "File uploaded and parsed successfully"
        }

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File encoding not supported. Please use UTF-8 encoded CSV files"
        )
    except csv.Error as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV parsing error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error during file upload: {str(e)}"
        )

@router.get("/list")
async def list_uploads(
    data_type: Optional[str] = None,
    limit: int = 50,
):
    """
    List uploaded files

    - **data_type**: Optional filter by data type
    - **limit**: Maximum number of results (default: 50)
    """
    uploads = list(uploads_storage.values())

    # Filter by data type if provided
    if data_type:
        uploads = [u for u in uploads if u.get('data_type') == data_type]

    # Sort by created_at descending
    uploads.sort(key=lambda x: x['created_at'], reverse=True)

    # Limit results
    uploads = uploads[:limit]

    return {
        "uploads": [
            {
                "id": u['id'],
                "filename": u['filename'],
                "file_type": u['file_type'],
                "size_bytes": u['size_bytes'],
                "data_type": u.get('data_type'),
                "metadata": u.get('metadata', {}),
                "created_at": u['created_at'].isoformat()
            }
            for u in uploads
        ],
        "total": len(uploads)
    }

@router.get("/{upload_id}")
async def get_upload(upload_id: str):
    """
    Get uploaded file data by ID

    - **upload_id**: Upload ID (UUID)
    """
    if upload_id not in uploads_storage:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found"
        )

    upload = uploads_storage[upload_id]

    return {
        "id": upload['id'],
        "filename": upload['filename'],
        "file_type": upload['file_type'],
        "size_bytes": upload['size_bytes'],
        "data_type": upload.get('data_type'),
        "data": upload.get('data', []),
        "metadata": upload.get('metadata', {}),
        "created_at": upload['created_at'].isoformat()
    }

@router.delete("/{upload_id}")
async def delete_upload(upload_id: str):
    """
    Delete uploaded file

    - **upload_id**: Upload ID (UUID)
    """
    if upload_id not in uploads_storage:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Upload not found"
        )

    del uploads_storage[upload_id]

    return {
        "message": "Upload deleted successfully",
        "id": upload_id
    }
