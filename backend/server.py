from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import uvicorn
import os
import shutil
import sys
import glob
import json
from pathlib import Path
from typing import Optional, List
from pydantic import BaseModel

# Add parent directory to import local modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import Veo3 Preprocessor
from veo3_preprocessor import Veo3Preprocessor

app = FastAPI(title="Audio-to-Visual Studio API")

# Setup directories
BASE_DIR = Path(__file__).parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs" / "veo_dataset"

UPLOAD_DIR.mkdir(exist_ok=True, parents=True)
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

# Mount static files
app.mount("/outputs", StaticFiles(directory=str(BASE_DIR / "outputs")), name="outputs")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# Job State
jobs = {}

class Veo3Request(BaseModel):
    audio_filename: str
    segment_length: float = 8.0
    fps: int = 30
    whisper_model: str = "base"
    extract_lyrics: bool = True
    export_mel: bool = True
    use_llm: bool = True
    output_dir: str = "outputs/veo_dataset"

def run_veo3_task(job_id: str, req: Veo3Request):
    try:
        jobs[job_id]["status"] = "processing"
        
        # Resolve audio path
        audio_path = UPLOAD_DIR / req.audio_filename
        if not audio_path.exists():
            raise FileNotFoundError(f"Audio file not found: {req.audio_filename}")
            
        processor = Veo3Preprocessor(
            output_dir=req.output_dir,
            segment_length=req.segment_length,
            fps=req.fps,
            whisper_model=req.whisper_model
        )
        
        # Run processing
        output_folder = processor.process_audio(
            str(audio_path),
            extract_lyrics=req.extract_lyrics,
            export_mel=req.export_mel,
            use_llm=req.use_llm
        )
        
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["output_folder"] = str(output_folder)
        
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)
        print(f"Job {job_id} failed: {e}")

@app.post("/api/veo3/generate")
async def generate_veo3(req: Veo3Request, background_tasks: BackgroundTasks):
    job_id = f"job_{len(jobs) + 1}"
    jobs[job_id] = {"status": "pending", "request": req.dict()}
    
    background_tasks.add_task(run_veo3_task, job_id, req)
    
    return {"job_id": job_id, "status": "started"}

@app.get("/api/veo3/status/{job_id}")
def get_job_status(job_id: str):
    return jobs.get(job_id, {"status": "not_found"})

@app.get("/api/veo3/datasets")
def list_datasets():
    # List subdirectories in output dir
    if not OUTPUT_DIR.exists():
        return []
    
    datasets = []
    for d in OUTPUT_DIR.iterdir():
        if d.is_dir():
            datasets.append({
                "name": d.name,
                "path": str(d),
                "modified": d.stat().st_mtime
            })
    # Sort by recent
    datasets.sort(key=lambda x: x['modified'], reverse=True)
    return datasets

@app.get("/api/veo3/dataset/{dataset_name}/chunks")
def list_dataset_chunks(dataset_name: str):
    dataset_path = OUTPUT_DIR / dataset_name
    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    chunks = []
    # Find JSON files
    for f in dataset_path.glob("*.json"):
        if f.name == "metadata.json":
            continue
            
        try:
            with open(f, 'r', encoding='utf-8') as json_file:
                data = json.load(json_file)
                chunks.append({
                    "filename": f.name,
                    "metadata": data.get("metadata", {}),
                    "visual_prompt": data.get("visual_prompt", {}).get("auto_prompt", "")[:50] + "..."
                })
        except Exception:
            pass # Skip malformed
            
    # Sort by chunk index logic (filename)
    chunks.sort(key=lambda x: x['filename'])
    return chunks

@app.get("/api/veo3/dataset/{dataset_name}/chunk/{chunk_filename}")
def get_chunk_details(dataset_name: str, chunk_filename: str):
    file_path = OUTPUT_DIR / dataset_name / chunk_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Chunk not found")
        
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

class ChunkUpdate(BaseModel):
    dataset_name: str
    chunk_filename: str
    content: dict

@app.put("/api/veo3/chunk/update")
def update_chunk(update: ChunkUpdate):
    file_path = OUTPUT_DIR / update.dataset_name / update.chunk_filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Chunk not found")
    
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(update.content, f, indent=4)
        return {"status": "updated", "message": "Chunk saved successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/veo3/dataset/{dataset_name}")
def delete_dataset(dataset_name: str):
    dataset_path = OUTPUT_DIR / dataset_name
    if not dataset_path.exists():
        raise HTTPException(status_code=404, detail="Dataset not found")
    
    try:
        shutil.rmtree(dataset_path)
        return {"status": "deleted", "message": f"Dataset {dataset_name} deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Mount React Frontend (Production)
dist_dir = BASE_DIR / "web_ui" / "dist"
if dist_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="assets")

# Configure CORS for React frontend (Dev mode)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
current_audio_file = None

@app.get("/api/")
def read_root():
    return {"status": "online", "message": "Audio-to-Visual Studio API is running"}

@app.get("/api/status")
def read_status():
    return {"status": "online", "message": "Audio-to-Visual Studio API is running"}

# SPA Catch-all route (Must be last)
@app.get("/{full_path:path}")
async def serve_react_app(full_path: str):
    # Pass through API requests if not matched above
    if full_path.startswith("api/") or full_path.startswith("uploads/") or full_path.startswith("outputs/"):
        raise HTTPException(status_code=404, detail="Not Found")
    
    # Serve React index.html
    if dist_dir.exists():
        return FileResponse(dist_dir / "index.html")
    return {"message": "React frontend not found. Run 'npm run build' in web_ui/"}

@app.get("/api/audio/status")
def get_audio_status():
    if current_audio_file:
        return {"filename": os.path.basename(current_audio_file), "path": current_audio_file}
    return {"filename": None}

@app.post("/api/upload_audio")
async def upload_audio(file: UploadFile = File(...)):
    global current_audio_file
    try:
        file_path = UPLOAD_DIR / file.filename
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        current_audio_file = str(file_path)
        return {
            "filename": file.filename, 
            "path": f"/uploads/{file.filename}", 
            "message": "Upload successful"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()
    
    # Disable reload in production (frozen)
    reload = not getattr(sys, 'frozen', False)
    
    uvicorn.run("backend.server:app", host="0.0.0.0", port=8000, reload=reload)
