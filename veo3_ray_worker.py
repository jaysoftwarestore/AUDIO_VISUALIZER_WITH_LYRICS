"""
Veo3 Ray Worker - Distributed Processing Pipeline
==================================================
Ray-based distributed processing for Veo3 pipeline with:
- Parallel audio processing
- Job status tracking
- Dashboard monitoring (http://localhost:8265)
- Progress callbacks

Usage:
    from veo3_ray_worker import Veo3RayProcessor
    
    processor = Veo3RayProcessor()
    job_id = processor.submit_job("audio.mp3")
    status = processor.get_job_status(job_id)
"""

import ray
from ray import serve
from typing import Dict, List, Optional, Any, Callable
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import time
import json
from loguru import logger


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class JobInfo:
    """Job tracking information."""
    job_id: str
    audio_path: str
    output_dir: str
    status: JobStatus
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    progress: float = 0.0
    current_step: str = "queued"
    total_chunks: int = 0
    processed_chunks: int = 0
    error: Optional[str] = None
    result_files: List[str] = None
    
    def __post_init__(self):
        if self.result_files is None:
            self.result_files = []
    
    def to_dict(self) -> Dict:
        return asdict(self)


# =============================================================================
# RAY ACTOR FOR VEO3 PROCESSING
# =============================================================================

@ray.remote
class Veo3WorkerActor:
    """
    Ray Actor for Veo3 audio processing.
    Each actor handles one audio file at a time.
    """
    
    def __init__(self, worker_id: int = 0):
        self.worker_id = worker_id
        self._current_job: Optional[str] = None
        
        # Lazy import to avoid loading heavy modules on actor creation
        self._preprocessor = None
    
    def _get_preprocessor(self, **kwargs):
        """Lazy load preprocessor."""
        if self._preprocessor is None:
            from veo3_preprocessor import Veo3Preprocessor
            self._preprocessor = Veo3Preprocessor(**kwargs)
        return self._preprocessor
    
    def process_audio(
        self,
        job_id: str,
        audio_path: str,
        output_dir: str,
        segment_length: float = 8.0,
        fps: int = 30,
        extract_lyrics: bool = True,
        export_mel: bool = True,
        whisper_model: str = "base"
    ) -> Dict[str, Any]:
        """
        Process a single audio file.
        
        Returns:
            Dict with job results including output files.
        """
        self._current_job = job_id
        
        try:
            logger.info(f"[Worker {self.worker_id}] Starting job {job_id}: {audio_path}")
            
            # Create preprocessor with specified settings
            preprocessor = Veo3Preprocessor(
                target_duration=segment_length,
                fps=fps,
                extract_lyrics=extract_lyrics,
                export_mel=export_mel,
                whisper_model=whisper_model
            )
            
            # Process audio
            json_files = preprocessor.process(audio_path, output_dir)
            
            result = {
                "status": "completed",
                "job_id": job_id,
                "output_dir": str(preprocessor.audio_path.parent / output_dir) if hasattr(preprocessor, 'audio_path') else output_dir,
                "files": [str(f) for f in json_files],
                "chunk_count": len(json_files),
                "worker_id": self.worker_id
            }
            
            logger.success(f"[Worker {self.worker_id}] Completed job {job_id}: {len(json_files)} chunks")
            return result
            
        except Exception as e:
            logger.error(f"[Worker {self.worker_id}] Job {job_id} failed: {e}")
            return {
                "status": "failed",
                "job_id": job_id,
                "error": str(e),
                "worker_id": self.worker_id
            }
        finally:
            self._current_job = None
    
    def get_current_job(self) -> Optional[str]:
        return self._current_job
    
    def get_worker_id(self) -> int:
        return self.worker_id


@ray.remote
def process_chunk_parallel(
    chunk_idx: int,
    start_time: float,
    end_time: float,
    section_type: str,
    audio_path: str,
    output_dir: str,
    bpm: float,
    fps: int
) -> Dict:
    """
    Process a single chunk in parallel.
    Used for parallelizing within a single audio file.
    """
    from veo3_preprocessor import Veo3Preprocessor
    
    # This is a lightweight task - actual implementation would
    # need the full preprocessor state, but this shows the pattern
    return {
        "chunk_idx": chunk_idx,
        "start_time": start_time,
        "end_time": end_time,
        "section_type": section_type,
        "status": "processed"
    }


# =============================================================================
# JOB MANAGER
# =============================================================================

@ray.remote
class JobManagerActor:
    """
    Central job manager for tracking all Veo3 processing jobs.
    Stores job status and provides query interface.
    """
    
    def __init__(self):
        self._jobs: Dict[str, JobInfo] = {}
        self._job_results: Dict[str, Dict] = {}
    
    def create_job(
        self,
        audio_path: str,
        output_dir: str = "outputs/veo_dataset"
    ) -> str:
        """Create a new job and return its ID."""
        job_id = str(uuid.uuid4())[:8]
        
        job = JobInfo(
            job_id=job_id,
            audio_path=audio_path,
            output_dir=output_dir,
            status=JobStatus.PENDING,
            created_at=datetime.now().isoformat()
        )
        
        self._jobs[job_id] = job
        logger.info(f"Created job {job_id} for {audio_path}")
        return job_id
    
    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        progress: float = None,
        current_step: str = None,
        error: str = None,
        result_files: List[str] = None
    ):
        """Update job status."""
        if job_id not in self._jobs:
            return
        
        job = self._jobs[job_id]
        job.status = status
        
        if progress is not None:
            job.progress = progress
        if current_step is not None:
            job.current_step = current_step
        if error is not None:
            job.error = error
        if result_files is not None:
            job.result_files = result_files
        
        if status == JobStatus.RUNNING and job.started_at is None:
            job.started_at = datetime.now().isoformat()
        elif status in [JobStatus.COMPLETED, JobStatus.FAILED]:
            job.completed_at = datetime.now().isoformat()
    
    def set_job_result(self, job_id: str, result: Dict):
        """Store job result."""
        self._job_results[job_id] = result
        
        if job_id in self._jobs:
            job = self._jobs[job_id]
            if result.get("status") == "completed":
                job.status = JobStatus.COMPLETED
                job.result_files = result.get("files", [])
                job.progress = 100.0
            else:
                job.status = JobStatus.FAILED
                job.error = result.get("error")
            job.completed_at = datetime.now().isoformat()
    
    def get_job(self, job_id: str) -> Optional[Dict]:
        """Get job info by ID."""
        if job_id in self._jobs:
            return self._jobs[job_id].to_dict()
        return None
    
    def get_job_result(self, job_id: str) -> Optional[Dict]:
        """Get job result by ID."""
        return self._job_results.get(job_id)
    
    def get_all_jobs(self) -> List[Dict]:
        """Get all jobs."""
        return [job.to_dict() for job in self._jobs.values()]
    
    def get_pending_jobs(self) -> List[Dict]:
        """Get all pending jobs."""
        return [
            job.to_dict() for job in self._jobs.values()
            if job.status == JobStatus.PENDING
        ]
    
    def get_running_jobs(self) -> List[Dict]:
        """Get all running jobs."""
        return [
            job.to_dict() for job in self._jobs.values()
            if job.status == JobStatus.RUNNING
        ]
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job."""
        if job_id in self._jobs:
            job = self._jobs[job_id]
            if job.status == JobStatus.PENDING:
                job.status = JobStatus.CANCELLED
                job.completed_at = datetime.now().isoformat()
                return True
        return False


# =============================================================================
# MAIN PROCESSOR CLASS
# =============================================================================

class Veo3RayProcessor:
    """
    High-level interface for Ray-based Veo3 processing.
    
    Usage:
        processor = Veo3RayProcessor(num_workers=4)
        job_id = processor.submit_job("audio.mp3")
        
        # Check status
        status = processor.get_job_status(job_id)
        
        # Wait for result
        result = processor.wait_for_job(job_id)
        
        # Dashboard: http://localhost:8265
    """
    
    def __init__(
        self,
        num_workers: int = 2,
        dashboard_host: str = "0.0.0.0",
        dashboard_port: int = 8265
    ):
        self.num_workers = num_workers
        self._initialized = False
        self._workers: List = []
        self._job_manager = None
        self._pending_futures: Dict[str, Any] = {}
        
        # Auto-initialize Ray
        self._init_ray(dashboard_host, dashboard_port)
    
    def _init_ray(self, dashboard_host: str, dashboard_port: int):
        """Initialize Ray cluster."""
        if not ray.is_initialized():
            ray.init(
                dashboard_host=dashboard_host,
                dashboard_port=dashboard_port,
                include_dashboard=True,
                ignore_reinit_error=True
            )
            logger.info(f"Ray initialized. Dashboard: http://localhost:{dashboard_port}")
        
        # Create job manager
        self._job_manager = JobManagerActor.remote()
        
        # Create worker pool
        self._workers = [
            Veo3WorkerActor.remote(worker_id=i)
            for i in range(self.num_workers)
        ]
        
        self._initialized = True
        logger.info(f"Created {self.num_workers} worker actors")
    
    def submit_job(
        self,
        audio_path: str,
        output_dir: str = "outputs/veo_dataset",
        segment_length: float = 8.0,
        fps: int = 30,
        extract_lyrics: bool = True,
        export_mel: bool = True,
        whisper_model: str = "base"
    ) -> str:
        """
        Submit an audio file for processing.
        
        Returns:
            Job ID for tracking
        """
        # Create job entry
        job_id = ray.get(self._job_manager.create_job.remote(audio_path, output_dir))
        
        # Find available worker (round-robin for simplicity)
        worker_idx = len(self._pending_futures) % self.num_workers
        worker = self._workers[worker_idx]
        
        # Update status to running
        ray.get(self._job_manager.update_job_status.remote(
            job_id, JobStatus.RUNNING, current_step="starting"
        ))
        
        # Submit to worker
        future = worker.process_audio.remote(
            job_id=job_id,
            audio_path=audio_path,
            output_dir=output_dir,
            segment_length=segment_length,
            fps=fps,
            extract_lyrics=extract_lyrics,
            export_mel=export_mel,
            whisper_model=whisper_model
        )
        
        # Store future for result retrieval
        self._pending_futures[job_id] = future
        
        # Set up callback to update job when done
        self._setup_completion_callback(job_id, future)
        
        return job_id
    
    def _setup_completion_callback(self, job_id: str, future):
        """Setup callback to update job status when complete."""
        import threading
        
        def callback():
            try:
                result = ray.get(future)
                ray.get(self._job_manager.set_job_result.remote(job_id, result))
            except Exception as e:
                ray.get(self._job_manager.set_job_result.remote(job_id, {
                    "status": "failed",
                    "error": str(e)
                }))
        
        thread = threading.Thread(target=callback, daemon=True)
        thread.start()
    
    def submit_batch(
        self,
        audio_paths: List[str],
        output_dir: str = "outputs/veo_dataset",
        **kwargs
    ) -> List[str]:
        """Submit multiple audio files for parallel processing."""
        job_ids = []
        for audio_path in audio_paths:
            job_id = self.submit_job(audio_path, output_dir, **kwargs)
            job_ids.append(job_id)
        return job_ids
    
    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Get current job status."""
        return ray.get(self._job_manager.get_job.remote(job_id))
    
    def get_job_result(self, job_id: str) -> Optional[Dict]:
        """Get job result (if completed)."""
        return ray.get(self._job_manager.get_job_result.remote(job_id))
    
    def wait_for_job(self, job_id: str, timeout: float = None) -> Dict:
        """Wait for job to complete and return result."""
        if job_id in self._pending_futures:
            try:
                result = ray.get(self._pending_futures[job_id], timeout=timeout)
                return result
            except ray.exceptions.GetTimeoutError:
                return {"status": "timeout", "job_id": job_id}
        return ray.get(self._job_manager.get_job_result.remote(job_id))
    
    def wait_for_batch(self, job_ids: List[str], timeout: float = None) -> List[Dict]:
        """Wait for multiple jobs to complete."""
        futures = [self._pending_futures.get(jid) for jid in job_ids if jid in self._pending_futures]
        if futures:
            results = ray.get(futures, timeout=timeout)
            return results
        return [self.get_job_result(jid) for jid in job_ids]
    
    def get_all_jobs(self) -> List[Dict]:
        """Get status of all jobs."""
        return ray.get(self._job_manager.get_all_jobs.remote())
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job."""
        return ray.get(self._job_manager.cancel_job.remote(job_id))
    
    def get_dashboard_url(self) -> str:
        """Get Ray dashboard URL."""
        return "http://localhost:8265"
    
    def shutdown(self):
        """Shutdown Ray cluster."""
        if ray.is_initialized():
            ray.shutdown()
            self._initialized = False
            logger.info("Ray cluster shutdown")


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

_global_processor: Optional[Veo3RayProcessor] = None


def get_processor(num_workers: int = 2) -> Veo3RayProcessor:
    """Get or create global processor instance."""
    global _global_processor
    if _global_processor is None:
        _global_processor = Veo3RayProcessor(num_workers=num_workers)
    return _global_processor


def submit_veo3_job(
    audio_path: str,
    output_dir: str = "outputs/veo_dataset",
    **kwargs
) -> str:
    """Quick submit a job using global processor."""
    processor = get_processor()
    return processor.submit_job(audio_path, output_dir, **kwargs)


def get_veo3_job_status(job_id: str) -> Optional[Dict]:
    """Quick get job status using global processor."""
    processor = get_processor()
    return processor.get_job_status(job_id)


# =============================================================================
# CLI SUPPORT
# =============================================================================

if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("Veo3 Ray Worker - Distributed Processing")
    print("=" * 60)
    print()
    print("Starting Ray cluster with dashboard...")
    
    processor = Veo3RayProcessor(num_workers=2)
    
    print(f"Dashboard URL: {processor.get_dashboard_url()}")
    print(f"Workers: {processor.num_workers}")
    print()
    
    if len(sys.argv) > 1:
        audio_path = sys.argv[1]
        print(f"Submitting job: {audio_path}")
        job_id = processor.submit_job(audio_path)
        print(f"Job ID: {job_id}")
        print("Waiting for completion...")
        result = processor.wait_for_job(job_id)
        print(f"Result: {json.dumps(result, indent=2)}")
    else:
        print("Usage: python veo3_ray_worker.py <audio_file>")
        print()
        print("Or use in code:")
        print("  from veo3_ray_worker import Veo3RayProcessor")
        print("  processor = Veo3RayProcessor()")
        print("  job_id = processor.submit_job('audio.mp3')")
        print()
        print("Keeping cluster alive for API usage...")
        print("Press Ctrl+C to shutdown")
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            processor.shutdown()
