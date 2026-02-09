"""
LLM Prompt Generator - Local Mistral-7B for Visual Prompts
===========================================================
Uses llama.cpp for fast local LLM inference.
Generates creative visual prompts from audio features + lyrics.

Performance Optimizations:
- Q4 quantization (4GB instead of 14GB)  
- GPU offload if CUDA available
- Prompt caching for identical inputs
- Lazy model loading (only loads when needed)
"""

import os
import hashlib
from pathlib import Path
from typing import Optional, Dict, Tuple
from functools import lru_cache

# Try loguru, fallback to standard logging
try:
    from loguru import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
        logger.addHandler(handler)
    # Add success method for compatibility
    logger.success = logger.info

# Model configuration
DEFAULT_MODEL_NAME = "TheBloke/Mistral-7B-Instruct-v0.2-GGUF"
DEFAULT_MODEL_FILE = "mistral-7b-instruct-v0.2.Q4_K_M.gguf"
MODELS_DIR = Path(__file__).parent / "models"


class LLMPromptGenerator:
    """
    Generate visual prompts using local Mistral-7B via llama.cpp.
    
    Features:
    - Lazy loading (model only loaded on first use)
    - GPU acceleration if available
    - Prompt caching
    - Graceful fallback to templates
    
    Performance Tips:
    - Q4_K_M offers best speed/quality balance
    - Set n_gpu_layers=-1 for full GPU offload
    - Use n_ctx=512 for short prompts (faster)
    """
    
    def __init__(
        self,
        model_path: Optional[str] = None,
        n_gpu_layers: int = -1,  # -1 = all layers on GPU
        n_ctx: int = 512,        # Context size (smaller = faster)
        n_threads: int = 4,      # CPU threads
        verbose: bool = False
    ):
        self.model_path = model_path
        self.n_gpu_layers = n_gpu_layers
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.verbose = verbose
        
        self._llm = None
        self._available = None
        self._cache: Dict[str, str] = {}
        
    @property
    def available(self) -> bool:
        """Check if LLM is available."""
        if self._available is None:
            self._available = self._check_availability()
        return self._available
    
    def _check_availability(self) -> bool:
        """Check if llama.cpp and model are available."""
        try:
            from llama_cpp import Llama
            model_path = self._get_model_path()
            return model_path is not None and model_path.exists()
        except ImportError:
            logger.warning("llama-cpp-python not installed")
            return False
        except Exception as e:
            logger.warning(f"LLM availability check failed: {e}")
            return False
    
    def _get_model_path(self) -> Optional[Path]:
        """Find or return model path."""
        # 1. Explicit path
        if self.model_path:
            path = Path(self.model_path)
            if path.exists():
                return path
        
        # 2. Environment variable
        env_path = os.environ.get("VEO3_LLM_MODEL")
        if env_path:
            path = Path(env_path)
            if path.exists():
                return path
        
        # 3. Local models directory
        local_path = MODELS_DIR / DEFAULT_MODEL_FILE
        if local_path.exists():
            return local_path
        
        # 4. Common locations
        common_paths = [
            Path.home() / ".cache" / "llm" / DEFAULT_MODEL_FILE,
            Path("C:/models") / DEFAULT_MODEL_FILE,
            Path("D:/models") / DEFAULT_MODEL_FILE,
        ]
        for path in common_paths:
            if path.exists():
                return path
        
        return None
    
    def download_model(self, force: bool = False) -> Optional[Path]:
        """
        Download the model from HuggingFace.
        
        Returns path to downloaded model, or None if failed.
        """
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        target_path = MODELS_DIR / DEFAULT_MODEL_FILE
        
        if target_path.exists() and not force:
            logger.info(f"Model already exists: {target_path}")
            return target_path
        
        try:
            from huggingface_hub import hf_hub_download
            
            logger.info(f"Downloading {DEFAULT_MODEL_FILE} from HuggingFace...")
            logger.info("This is a ~4GB download, please wait...")
            
            downloaded_path = hf_hub_download(
                repo_id=DEFAULT_MODEL_NAME,
                filename=DEFAULT_MODEL_FILE,
                local_dir=MODELS_DIR,
                local_dir_use_symlinks=False
            )
            
            logger.success(f"Model downloaded to: {downloaded_path}")
            return Path(downloaded_path)
            
        except ImportError:
            logger.error("huggingface-hub not installed: pip install huggingface-hub")
            return None
        except Exception as e:
            logger.error(f"Model download failed: {e}")
            return None
    
    def _load_model(self):
        """Lazy load the model."""
        if self._llm is not None:
            return
        
        model_path = self._get_model_path()
        if not model_path:
            raise RuntimeError("Model not found. Run download_model() first.")
        
        try:
            from llama_cpp import Llama
            
            logger.info(f"Loading LLM: {model_path.name}")
            
            self._llm = Llama(
                model_path=str(model_path),
                n_gpu_layers=self.n_gpu_layers,
                n_ctx=self.n_ctx,
                n_threads=self.n_threads,
                verbose=self.verbose
            )
            
            logger.success("LLM loaded successfully")
            
        except Exception as e:
            logger.error(f"Failed to load LLM: {e}")
            self._llm = None
            raise
    
    def generate_prompt(
        self,
        section_type: str,
        energy_level: str,
        mood: str,
        dominant_freq: str,
        lyrics: str = "",
        bpm: float = 120.0,
        temperature: float = 0.7,
        max_tokens: int = 150
    ) -> str:
        """
        Generate a creative visual prompt using LLM.
        
        Args:
            section_type: verse, chorus, drop, etc.
            energy_level: low, medium, high
            mood: calm, intense, euphoric, etc.
            dominant_freq: bass, mid, high
            lyrics: Lyrics snippet for context
            bpm: Beats per minute
            temperature: Creativity (0.0-1.0)
            max_tokens: Max output length
        
        Returns:
            Generated visual prompt string
        """
        # Create cache key
        cache_key = self._make_cache_key(
            section_type, energy_level, mood, dominant_freq, lyrics, bpm
        )
        
        if cache_key in self._cache:
            return self._cache[cache_key]
        
        # Check if model available
        if not self.available:
            # Fallback to template
            return self._template_fallback(
                section_type, energy_level, mood, dominant_freq, lyrics, bpm
            )
        
        try:
            self._load_model()
            
            # Build instruction prompt
            system_prompt = """You are a visual director for music videos. Generate short, vivid scene descriptions for AI video generation. Be creative and specific. Output only the scene description, no explanations."""
            
            user_prompt = f"""Create a visual scene description for this music segment:
- Section: {section_type}
- Energy: {energy_level}  
- Mood: {mood}
- Dominant frequency: {dominant_freq}
- BPM: {bpm}
- Lyrics: "{lyrics[:100] if lyrics else 'instrumental'}"

Generate a short (2-3 sentences) vivid visual prompt for AI video generation:"""

            # Mistral instruct format
            prompt = f"<s>[INST] {system_prompt}\n\n{user_prompt} [/INST]"
            
            # Generate
            output = self._llm(
                prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                stop=["</s>", "[INST]"],
                echo=False
            )
            
            result = output["choices"][0]["text"].strip()
            
            # Cache result
            self._cache[cache_key] = result
            
            return result
            
        except Exception as e:
            logger.warning(f"LLM generation failed: {e}, using template")
            return self._template_fallback(
                section_type, energy_level, mood, dominant_freq, lyrics, bpm
            )
    
    def _make_cache_key(self, *args) -> str:
        """Create cache key from arguments."""
        key_str = "|".join(str(a) for a in args)
        return hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    def _template_fallback(
        self,
        section_type: str,
        energy_level: str,
        mood: str,
        dominant_freq: str,
        lyrics: str,
        bpm: float
    ) -> str:
        """Generate prompt using rule-based templates."""
        
        # Section-specific bases
        section_bases = {
            "intro": "Ethereal atmosphere emerging from darkness",
            "verse": "Flowing abstract visuals with smooth transitions",
            "prechorus": "Building tension with rising energy",
            "chorus": "Explosive vibrant colors and dynamic movement",
            "drop": "Maximum intensity strobe effects and neon bursts",
            "bridge": "Emotional atmospheric interlude with reflective mood",
            "outro": "Fading energy dissolving into peaceful resolution",
            "unknown": "Dynamic music visualization"
        }
        
        # Energy modifiers
        energy_mods = {
            "high": "intense, explosive, rapid movement",
            "medium": "flowing, dynamic, rhythmic",
            "low": "calm, gentle, subtle motion"
        }
        
        # Frequency modifiers  
        freq_mods = {
            "bass": "deep pulsing waves, geometric shapes",
            "mid": "flowing liquid forms, organic patterns",
            "high": "sparkling particles, crystalline structures"
        }
        
        # Build prompt
        base = section_bases.get(section_type, section_bases["unknown"])
        energy_mod = energy_mods.get(energy_level, "dynamic")
        freq_mod = freq_mods.get(dominant_freq, "abstract forms")
        
        prompt = f"{base}, {energy_mod}, {freq_mod}, {int(bpm)} BPM"
        
        # Add lyrics hint if available
        if lyrics and len(lyrics) > 10:
            prompt += f", inspired by: '{lyrics[:50]}...'"
        
        return prompt
    
    def cleanup(self):
        """Release model from memory."""
        if self._llm is not None:
            del self._llm
            self._llm = None
            
            # Force garbage collection
            import gc
            gc.collect()
            
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except ImportError:
                pass
            
            logger.info("LLM resources released")


# Singleton instance for reuse
_generator: Optional[LLMPromptGenerator] = None


def get_llm_generator() -> LLMPromptGenerator:
    """Get or create the global LLM generator instance."""
    global _generator
    if _generator is None:
        _generator = LLMPromptGenerator()
    return _generator


def download_mistral_model() -> Optional[Path]:
    """Convenience function to download the model."""
    gen = LLMPromptGenerator()
    return gen.download_model()


if __name__ == "__main__":
    print("LLM Prompt Generator")
    print("=" * 40)
    
    gen = LLMPromptGenerator()
    
    print(f"LLM Available: {gen.available}")
    
    model_path = gen._get_model_path()
    if model_path:
        print(f"Model Path: {model_path}")
    else:
        print("Model not found. Downloading...")
        path = gen.download_model()
        if path:
            print(f"Downloaded to: {path}")
        else:
            print("Download failed")
