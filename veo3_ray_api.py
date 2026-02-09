"""
Veo3 Ray API - REST Endpoints for UI Integration
=================================================
FastAPI endpoints for managing Veo3 jobs via Ray.

Endpoints:
    POST   /api/veo3/jobs              - Submit new job
    GET    /api/veo3/jobs              - List all jobs
    GET    /api/veo3/jobs/{job_id}     - Get job status
    GET    /api/veo3/jobs/{job_id}/result - Get job result
    DELETE /api/veo3/jobs/{job_id}     - Cancel job
    GET    /api/veo3/dashboard         - Get dashboard URL
    
Usage:
    uvicorn veo3_ray_api:app --port 4001
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os

# Import Ray processor
from veo3_ray_worker import Veo3RayProcessor, get_processor


# =============================================================================
# PYDANTIC MODELS
# =============================================================================

class JobSubmitRequest(BaseModel):
    """Request to submit a new Veo3 job."""
    audio_path: str
    output_dir: str = "outputs/veo_dataset"
    segment_length: float = 8.0
    fps: int = 30
    extract_lyrics: bool = True
    export_mel: bool = True
    whisper_model: str = "base"


class JobSubmitResponse(BaseModel):
    """Response after submitting a job."""
    job_id: str
    status: str
    message: str


class BatchSubmitRequest(BaseModel):
    """Request to submit multiple jobs."""
    audio_paths: List[str]
    output_dir: str = "outputs/veo_dataset"
    segment_length: float = 8.0
    fps: int = 30
    extract_lyrics: bool = True
    export_mel: bool = True


class JobStatusResponse(BaseModel):
    """Job status response."""
    job_id: str
    status: str
    progress: float
    current_step: str
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]
    audio_path: str
    output_dir: str
    error: Optional[str]
    result_files: List[str]


class DashboardResponse(BaseModel):
    """Dashboard information response."""
    url: str
    workers: int
    status: str


# =============================================================================
# FASTAPI APP
# =============================================================================

app = FastAPI(
    title="Veo3 Ray API",
    description="Distributed Veo3 audio processing with Ray",
    version="1.0.0"
)

# CORS for UI access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global processor (lazy init)
_processor: Optional[Veo3RayProcessor] = None


def get_ray_processor() -> Veo3RayProcessor:
    """Get or create Ray processor."""
    global _processor
    if _processor is None:
        num_workers = int(os.environ.get("VEO3_WORKERS", "2"))
        _processor = Veo3RayProcessor(num_workers=num_workers)
    return _processor


# =============================================================================
# API ENDPOINTS
# =============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize Ray on startup."""
    get_ray_processor()


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown Ray on app shutdown."""
    global _processor
    if _processor:
        _processor.shutdown()


@app.get("/")
async def root():
    """API root."""
    return {
        "service": "Veo3 Ray API",
        "version": "1.0.0",
        "endpoints": {
            "submit_job": "POST /api/veo3/jobs",
            "list_jobs": "GET /api/veo3/jobs",
            "get_status": "GET /api/veo3/jobs/{job_id}",
            "get_result": "GET /api/veo3/jobs/{job_id}/result",
            "cancel_job": "DELETE /api/veo3/jobs/{job_id}",
            "dashboard": "GET /api/veo3/dashboard"
        }
    }


@app.post("/api/veo3/jobs", response_model=JobSubmitResponse)
async def submit_job(request: JobSubmitRequest):
    """Submit a new Veo3 processing job."""
    processor = get_ray_processor()
    
    try:
        job_id = processor.submit_job(
            audio_path=request.audio_path,
            output_dir=request.output_dir,
            segment_length=request.segment_length,
            fps=request.fps,
            extract_lyrics=request.extract_lyrics,
            export_mel=request.export_mel,
            whisper_model=request.whisper_model
        )
        
        return JobSubmitResponse(
            job_id=job_id,
            status="submitted",
            message=f"Job {job_id} submitted for processing"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/veo3/jobs/batch")
async def submit_batch(request: BatchSubmitRequest):
    """Submit multiple audio files for parallel processing."""
    processor = get_ray_processor()
    
    try:
        job_ids = processor.submit_batch(
            audio_paths=request.audio_paths,
            output_dir=request.output_dir,
            segment_length=request.segment_length,
            fps=request.fps,
            extract_lyrics=request.extract_lyrics,
            export_mel=request.export_mel
        )
        
        return {
            "job_ids": job_ids,
            "count": len(job_ids),
            "status": "submitted",
            "message": f"Submitted {len(job_ids)} jobs for processing"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/veo3/jobs")
async def list_jobs():
    """List all jobs."""
    processor = get_ray_processor()
    jobs = processor.get_all_jobs()
    return {
        "jobs": jobs,
        "count": len(jobs)
    }


@app.get("/api/veo3/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Get status of a specific job."""
    processor = get_ray_processor()
    status = processor.get_job_status(job_id)
    
    if status is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    
    return status


@app.get("/api/veo3/jobs/{job_id}/result")
async def get_job_result(job_id: str):
    """Get result of a completed job."""
    processor = get_ray_processor()
    result = processor.get_job_result(job_id)
    
    if result is None:
        status = processor.get_job_status(job_id)
        if status is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        if status.get("status") != "completed":
            raise HTTPException(
                status_code=400,
                detail=f"Job {job_id} is not completed yet. Status: {status.get('status')}"
            )
    
    return result


@app.delete("/api/veo3/jobs/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a pending job."""
    processor = get_ray_processor()
    success = processor.cancel_job(job_id)
    
    if not success:
        status = processor.get_job_status(job_id)
        if status is None:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel job in status: {status.get('status')}"
        )
    
    return {"job_id": job_id, "status": "cancelled"}


@app.get("/api/veo3/dashboard", response_model=DashboardResponse)
async def get_dashboard():
    """Get Ray dashboard information."""
    processor = get_ray_processor()
    return DashboardResponse(
        url=processor.get_dashboard_url(),
        workers=processor.num_workers,
        status="running"
    )


@app.get("/api/veo3/health")
async def health_check():
    """Health check endpoint."""
    import ray
    return {
        "status": "healthy",
        "ray_initialized": ray.is_initialized(),
        "workers": get_ray_processor().num_workers
    }


# =============================================================================
# RUN SERVER
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    port = int(os.environ.get("VEO3_API_PORT", "4001"))
    workers = os.environ.get("VEO3_WORKERS", "2")
    
    print("=" * 60)
    print("Veo3 Ray API Server")
    print("=" * 60)
    print(f"API Port: {port}")
    print(f"Workers: {workers}")
    print(f"Dashboard: http://localhost:8265")
    print("=" * 60)
    
    uvicorn.run(
        "veo3_ray_api:app",
        host="0.0.0.0",
        port=port,
        reload=False
    )
