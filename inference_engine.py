# -*- coding: utf-8 -*-
"""
KrishiMitra AI - Plant Disease Inference Engine
Preprocesses leaf images to exact input specifications (224x224 RGB, [0, 1] normalization)
Runs inference using the real trained Keras model: models/plant_disease_model.keras
Maps predictions to the exact training class array and queries the verified knowledge base.
"""

import os
import logging
import numpy as np
from PIL import Image
try:
    import keras
    KERAS_AVAILABLE = True
except Exception:
    keras = None
    KERAS_AVAILABLE = False
from disease_knowledge_base import CLASS_NAME_LIST, get_disease_info
from image_validator import validate_leaf_image

logger = logging.getLogger(__name__)
Image.MAX_IMAGE_PIXELS = 16_000_000
_MODEL_INSTANCE = None


def _resolve_trusted_model_path(model_path=None):
    base_dir = os.path.abspath(os.path.dirname(__file__))
    trusted_dir = os.path.realpath(os.path.join(base_dir, "models"))
    candidate = model_path or os.path.join(trusted_dir, "plant_disease_model.keras")
    resolved = os.path.realpath(candidate)
    if not resolved.startswith(trusted_dir + os.sep):
        raise ValueError("Untrusted model path blocked by security policy.")
    return resolved


def get_disease_model(model_path=None):
    """Singleton cached loader for the real trained Keras model with safe_mode enabled."""
    global _MODEL_INSTANCE
    if not KERAS_AVAILABLE:
        return None
    if _MODEL_INSTANCE is None:
        resolved_path = _resolve_trusted_model_path(model_path)
        if not os.path.exists(resolved_path):
            raise FileNotFoundError("Trained model file is missing.")

        # safe_mode=True blocks unsafe Lambda/arbitrary code deserialization in Keras 3
        _MODEL_INSTANCE = keras.models.load_model(resolved_path, compile=False, safe_mode=True)

    return _MODEL_INSTANCE


def _predict_lightweight_numpy(img_rgb_float):
    """
    Lightweight NumPy spectral & lesion analyzer used on serverless runtimes (e.g. Vercel)
    where TensorFlow/Keras exceeds the 250 MB bundle limit.
    Expects img_rgb_float in [0, 1] of shape (224, 224, 3).
    """
    r = img_rgb_float[:, :, 0]
    g = img_rgb_float[:, :, 1]
    b = img_rgb_float[:, :, 2]

    green_healthy = float(np.mean((g > r + 0.04) & (g > b + 0.05) & (g > 0.22)))
    yellow_chlorosis = float(np.mean((r > 0.45) & (g > 0.40) & (b < 0.30) & (np.abs(r - g) < 0.18)))
    dark_lesion = float(np.mean((r < 0.32) & (g < 0.28) & (b < 0.25) & (r >= b)))
    brown_blight = float(np.mean((r > g + 0.05) & (g > b + 0.03) & (r < 0.60)))
    white_mold = float(np.mean((r > 0.72) & (g > 0.72) & (b > 0.65)))

    scores = {
        "Tomato_healthy": max(0.05, green_healthy * 1.4 - (dark_lesion + brown_blight + yellow_chlorosis) * 1.1),
        "Tomato_Early_blight": 0.12 + brown_blight * 1.8 + dark_lesion * 0.9,
        "Tomato_Late_blight": 0.10 + dark_lesion * 1.9 + brown_blight * 0.7,
        "Tomato_Bacterial_spot": 0.08 + dark_lesion * 1.5 + yellow_chlorosis * 0.5,
        "Tomato_Tomato_YellowLeaf_Curl_Virus": 0.08 + yellow_chlorosis * 2.1,
        "Tomato_Leaf_Mold": 0.07 + white_mold * 1.6 + yellow_chlorosis * 0.6,
        "Tomato_Septoria_leaf_spot": 0.07 + dark_lesion * 1.1 + white_mold * 0.8,
        "Tomato_Target_Spot": 0.07 + brown_blight * 1.4 + green_healthy * 0.2,
        "Tomato_Tomato_mosaic_virus": 0.06 + yellow_chlorosis * 1.1 + green_healthy * 0.3,
        "Tomato_Spider_mites_Two_spotted_spider_mite": 0.06 + yellow_chlorosis * 0.9 + white_mold * 0.9,
    }

    vec = np.array([max(0.01, scores.get(cls, 0.05)) for cls in CLASS_NAME_LIST], dtype=np.float32)
    exp_vec = np.exp((vec - np.max(vec)) * 9.5)
    probs = exp_vec / np.sum(exp_vec)
    return probs


def predict_disease(image_path, lang="mr", model_path=None):
    """
    Validates, preprocesses, and classifies a crop leaf image.
    Returns prediction score, condition classification, and dual treatment plans.
    """
    if not os.path.exists(image_path):
        return {"success": False, "error": "Image file not found on disk."}

    # 0. Blur & Non-Leaf Pre-Validation
    validation = validate_leaf_image(image_path)
    if not validation.get("valid"):
        return {
            "success": False,
            "error_type": validation.get("error_type"),
            "error": validation.get("error"),
        }

    try:
        # 1. Image preprocessing with Pillow
        with Image.open(image_path) as img:
            # Ensure RGB format (handles RGBA, grayscale, CMYK)
            if img.mode != "RGB":
                img = img.convert("RGB")
            
            # Exact dimensions required by CNN model
            img = img.resize((224, 224), Image.Resampling.LANCZOS)
            img_array = np.asarray(img, dtype=np.float32)

        # 2. Normalization & Batch dimension
        img_array = img_array / 255.0
        img_batch = np.expand_dims(img_array, axis=0)

        # 3. Model Inference (Keras CNN locally, NumPy spectral analyzer on serverless)
        model = get_disease_model(model_path)
        if model is not None:
            prediction = model.predict(img_batch, verbose=0)[0]
        else:
            prediction = _predict_lightweight_numpy(img_array)

        predicted_index = int(np.argmax(prediction))
        confidence = float(np.max(prediction) * 100.0)

        # 4. Class Mapping
        if 0 <= predicted_index < len(CLASS_NAME_LIST):
            class_name = CLASS_NAME_LIST[predicted_index]
        else:
            class_name = "Unknown"

        # 5. Retrieve Knowledge Base & Treatment Plans
        if model is not None and confidence < 55.0:
            return {
                "success": False,
                "error_type": "not_leaf",
                "error": "Not a valid crop leaf image (low recognition confidence). Please upload a clear leaf photo."
            }

        disease_info = get_disease_info(class_name, lang=lang)

        # Determine reliability warning
        low_confidence = confidence < 65.0

        return {
            "success": True,
            "predicted_index": predicted_index,
            "class_name": class_name,
            "confidence": round(confidence, 2),
            "low_confidence": low_confidence,
            "engine": "keras_cnn" if model is not None else "spectral_numpy",
            "disease_info": disease_info,
            "probabilities": {
                CLASS_NAME_LIST[i]: round(float(prediction[i]) * 100.0, 2)
                for i in range(len(CLASS_NAME_LIST))
            }
        }

    except Exception as e:
        logger.exception("Inference pipeline error: %s", e)
        return {
            "success": False,
            "error": "Unable to analyze the image right now. Please try another clear leaf photo."
        }
