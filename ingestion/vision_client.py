"""Vision language model client for image analysis."""

from __future__ import annotations

import asyncio
import base64
import logging
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from PIL import Image

logger = logging.getLogger(__name__)


class VisionClient:
    """Async client for vision language model (Ollama qwen2-vl)."""

    def __init__(
        self,
        endpoint: str,
        model: str,
        timeout: int = 120,
        max_image_size_mb: int = 100,
        prompt_template: str = "",
    ) -> None:
        """
        Initialize vision client.
        
        Args:
            endpoint: Ollama API endpoint (e.g., http://localhost:11434)
            model: Vision model name (e.g., qwen2-vl:8b)
            timeout: Request timeout in seconds
            max_image_size_mb: Maximum image size before resizing
            prompt_template: Detailed prompt for image analysis
        """
        self._endpoint = endpoint.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._max_image_size_mb = max_image_size_mb
        self._prompt = prompt_template or self._default_prompt()
        self._logger = logging.getLogger(__name__)
    
        self.pull_model()
        
        # Test connection to Ollama
        self._test_connection()
    
    def pull_model(self) -> None:
        """Pull the vision model from Ollama server."""
        try:
            import requests
            
            response = requests.post(
                f"{self._endpoint}/api/pull",
                json={"model": self._model},
                timeout=10,
            )
            response.raise_for_status()
            self._logger.info("Successfully pulled model '%s' from Ollama.", self._model)
        except Exception as e:
            self._logger.warning(
                "Failed to pull model '%s' from Ollama: %s", self._model, e
            )

    @staticmethod
    def _default_prompt() -> str:
        """Default prompt for image analysis."""
        return (
            "Analyze this image in comprehensive detail. Describe all visual elements, "
            "text content, data, diagrams, and any other significant information."
        )

    def _test_connection(self) -> None:
        """Test connection to Ollama server and check if model is available."""
        try:
            import requests
            
            # Test if Ollama server is reachable
            response = requests.get(f"{self._endpoint}/api/tags", timeout=5)
            response.raise_for_status()
            
            # Check if the vision model is available
            models = response.json().get("models", [])
            model_names = [m.get("name", "") for m in models]
            
            if not any(self._model in name for name in model_names):
                self._logger.warning(
                    "Vision model '%s' not found in Ollama. Available models: %s. "
                    "Please run: ollama pull %s",
                    self._model,
                    ", ".join(model_names) if model_names else "none",
                    self._model
                )
            else:
                self._logger.info(
                    "Vision client connected to Ollama at %s with model %s",
                    self._endpoint,
                    self._model
                )
        
        except Exception as e:
            self._logger.warning(
                "Could not connect to Ollama at %s: %s. Vision processing may fail.",
                self._endpoint,
                e
            )

    def _resize_image_if_needed(self, image_path: Path) -> bytes:
        """
        Resize image if it exceeds size limit or is too large for fast processing.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Image bytes (original or resized)
        """
        with Image.open(image_path) as img:
            width, height = img.size
            file_size_mb = image_path.stat().st_size / (1024 * 1024)
            
            # Max dimensions for fast processing (vision models work well with smaller images)
            max_dimension = 1024  # Optimal for vision models
            
            # Check if resizing is needed (by size or dimensions)
            needs_resize = (
                file_size_mb > self._max_image_size_mb or
                width > max_dimension or
                height > max_dimension
            )
            
            if not needs_resize:
                return image_path.read_bytes()
            
            self._logger.info(
                "Resizing image %s (%dx%d, %.2f MB) for faster processing",
                image_path.name,
                width,
                height,
                file_size_mb
            )
            
            # Calculate new dimensions
            if width > height:
                new_width = min(width, max_dimension)
                new_height = int(height * (new_width / width))
            else:
                new_height = min(height, max_dimension)
                new_width = int(width * (new_height / height))
            
            # Resize with high-quality algorithm
            img_resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Convert to RGB if needed (for JPEG compatibility)
            if img_resized.mode not in ('RGB', 'L'):
                img_resized = img_resized.convert('RGB')
            
            # Save to bytes with optimization
            buffer = BytesIO()
            # Use JPEG for photos, PNG for diagrams/screenshots
            if img.format in ('JPEG', 'JPG') or 'photo' in str(image_path).lower():
                img_resized.save(buffer, format='JPEG', quality=85, optimize=True)
            else:
                img_resized.save(buffer, format='PNG', optimize=True)
            
            compressed_size = len(buffer.getvalue()) / (1024 * 1024)
            self._logger.info(
                "Image resized to %dx%d (%.2f MB -> %.2f MB)",
                new_width,
                new_height,
                file_size_mb,
                compressed_size
            )
            
            return buffer.getvalue()

    def _encode_image(self, image_path: Path) -> str:
        """
        Encode image to base64 string.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Base64 encoded image string
        """
        image_bytes = self._resize_image_if_needed(image_path)
        return base64.b64encode(image_bytes).decode("utf-8")

    async def analyze_image(self, image_path: Path) -> Optional[str]:
        """
        Analyze an image and return detailed description.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Detailed image description or None if analysis fails
        """
        try:
            self._logger.info(
                "Analyzing image: %s (%.2f MB)",
                image_path.name,
                image_path.stat().st_size / (1024 * 1024)
            )
            
            # Encode image
            image_base64 = self._encode_image(image_path)
            
            # Prepare request payload for Ollama vision API
            # Vision models use the /api/chat endpoint with messages format
            payload = {
                "model": self._model,
                "messages": [
                    {
                        "role": "user",
                        "content": self._prompt,
                        "images": [image_base64],
                    }
                ],
                "stream": False,
                "options": {
                    "temperature": 0.3,  # Lower = more focused, faster
                    "num_predict": 500,  # Limit response length for speed
                    "top_k": 40,
                    "top_p": 0.9,
                }
            }
            
            # Make async request to the chat endpoint
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._endpoint}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                
                result = response.json()
                # Extract message content from chat response
                message = result.get("message", {})
                description = message.get("content", "").strip()
                
                if not description:
                    self._logger.warning("Empty response for image: %s", image_path)
                    return None
                
                self._logger.debug("Successfully analyzed image: %s", image_path.name)
                return description
                
        except httpx.TimeoutException:
            self._logger.error("Timeout analyzing image: %s", image_path)
            return None
        except httpx.HTTPError as e:
            self._logger.error("HTTP error analyzing image %s: %s", image_path, e)
            return None
        except Exception as e:
            self._logger.error("Unexpected error analyzing image %s: %s", image_path, e)
            return None

    async def analyze_images_batch(
        self,
        image_paths: List[Path],
        max_concurrent: int = 5,
    ) -> Dict[Path, Optional[str]]:
        """
        Analyze multiple images concurrently with rate limiting.
        
        Args:
            image_paths: List of image file paths
            max_concurrent: Maximum number of concurrent requests
            
        Returns:
            Dictionary mapping image paths to their descriptions
        """
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def analyze_with_limit(path: Path) -> tuple[Path, Optional[str]]:
            async with semaphore:
                description = await self.analyze_image(path)
                return path, description
        
        tasks = [analyze_with_limit(path) for path in image_paths]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        output: Dict[Path, Optional[str]] = {}
        for result in results:
            if isinstance(result, Exception):
                self._logger.error(f"Batch analysis error: {result}")
                continue
            path, description = result
            output[path] = description
        
        return output


def create_vision_client_from_config(config: Dict[str, Any]) -> VisionClient:
    """
    Create VisionClient from configuration dictionary.
    
    Args:
        config: Configuration dict with vision_model settings
        
    Returns:
        Configured VisionClient instance
    """
    vision_config = config.get("llm", {}).get("vision_model", {})
    
    return VisionClient(
        endpoint=vision_config.get("endpoint", "http://localhost:11434"),
        model=vision_config.get("model", "qwen2-vl:8b"),
        timeout=vision_config.get("timeout_seconds", 120),
        max_image_size_mb=vision_config.get("max_image_size_mb", 100),
        prompt_template=vision_config.get("prompt", ""),
    )
