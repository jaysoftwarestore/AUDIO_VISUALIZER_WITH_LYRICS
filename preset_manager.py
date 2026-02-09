"""
Preset Manager v2.0
====================
Load and apply preset configurations for the visualizer.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from loguru import logger


@dataclass
class Preset:
    """Loaded preset configuration."""
    name: str
    description: str
    version: str
    visualizer: Dict[str, Any]
    lyrics: Dict[str, Any]
    camera: Dict[str, Any]
    effects: Dict[str, Any]
    
    @classmethod
    def from_dict(cls, data: Dict) -> "Preset":
        return cls(
            name=data.get("name", "Unknown"),
            description=data.get("description", ""),
            version=data.get("version", "1.0"),
            visualizer=data.get("visualizer", {}),
            lyrics=data.get("lyrics", {}),
            camera=data.get("camera", {}),
            effects=data.get("effects", {})
        )


class PresetManager:
    """Manages loading and applying presets."""
    
    def __init__(self, presets_dir: Optional[str] = None):
        if presets_dir:
            self.presets_dir = Path(presets_dir)
        else:
            self.presets_dir = Path(__file__).parent / "presets"
        
        self.presets: Dict[str, Preset] = {}
        self._load_presets()
    
    def _load_presets(self):
        """Load all presets from the presets directory."""
        if not self.presets_dir.exists():
            logger.warning(f"Presets directory not found: {self.presets_dir}")
            return
        
        for preset_file in self.presets_dir.glob("*.json"):
            try:
                with open(preset_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                preset = Preset.from_dict(data)
                key = preset_file.stem  # filename without extension
                self.presets[key] = preset
                logger.debug(f"Loaded preset: {preset.name}")
                
            except Exception as e:
                logger.error(f"Failed to load preset {preset_file}: {e}")
        
        logger.info(f"Loaded {len(self.presets)} presets")
    
    def get_preset_names(self) -> List[str]:
        """Get list of available preset names (display names)."""
        return [p.name for p in self.presets.values()]
    
    def get_preset_keys(self) -> List[str]:
        """Get list of preset keys (filenames)."""
        return list(self.presets.keys())
    
    def get_preset(self, key: str) -> Optional[Preset]:
        """Get a preset by key."""
        return self.presets.get(key)
    
    def get_preset_by_name(self, name: str) -> Optional[Preset]:
        """Get a preset by display name."""
        for preset in self.presets.values():
            if preset.name == name:
                return preset
        return None
    
    def apply_preset(self, key: str, target: Dict[str, Any]) -> Dict[str, Any]:
        """Apply preset settings to a target configuration."""
        preset = self.get_preset(key)
        if not preset:
            return target
        
        # Merge preset settings
        if preset.visualizer:
            target.setdefault('visualizer', {}).update(preset.visualizer)
        if preset.lyrics:
            target.setdefault('lyrics', {}).update(preset.lyrics)
        if preset.camera:
            target.setdefault('camera', {}).update(preset.camera)
        if preset.effects:
            target.setdefault('effects', {}).update(preset.effects)
        
        return target


def get_available_presets() -> List[str]:
    """Get list of available preset display names."""
    manager = PresetManager()
    return manager.get_preset_names()


def load_preset(name: str) -> Optional[Preset]:
    """Load a preset by name."""
    manager = PresetManager()
    return manager.get_preset_by_name(name)


if __name__ == "__main__":
    print("Preset Manager v2.0")
    manager = PresetManager()
    print(f"Available presets: {manager.get_preset_names()}")
