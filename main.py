#!/usr/bin/env python3
"""google-getter: Fetch satellite imagery and recolor with art palettes."""

import argparse
import io
import logging
import math
import os
import random
import sys

import numpy as np
import requests
from dotenv import load_dotenv
from PIL import Image
from PIL.PngImagePlugin import PngInfo

logger = logging.getLogger(__name__)

# Thematic class indices
CLASS_SNOW = 0
CLASS_WATER = 1
CLASS_VEGETATION = 2
CLASS_DESERT = 3
CLASS_URBAN = 4
CLASS_BARE_EARTH = 5

CLASS_NAMES = {
    CLASS_SNOW: "Snow/Ice",
    CLASS_WATER: "Water",
    CLASS_VEGETATION: "Vegetation",
    CLASS_DESERT: "Desert/Sand",
    CLASS_URBAN: "Urban/Built",
    CLASS_BARE_EARTH: "Bare Earth",
}

# fmt: off
PALETTES = [
    {
        "name": "Mondrian",
        "colors": {
            CLASS_SNOW:       (245, 245, 245),
            CLASS_WATER:      (0, 0, 142),
            CLASS_VEGETATION: (255, 210, 0),
            CLASS_DESERT:     (221, 1, 0),
            CLASS_URBAN:      (255, 255, 255),
            CLASS_BARE_EARTH: (0, 0, 0),
        },
    },
    {
        "name": "Bauhaus",
        "colors": {
            CLASS_SNOW:       (255, 255, 255),
            CLASS_WATER:      (0, 98, 160),
            CLASS_VEGETATION: (227, 35, 34),
            CLASS_DESERT:     (246, 193, 66),
            CLASS_URBAN:      (0, 0, 0),
            CLASS_BARE_EARTH: (85, 85, 85),
        },
    },
    {
        "name": "Pastel Dream",
        "colors": {
            CLASS_SNOW:       (255, 255, 255),
            CLASS_WATER:      (174, 198, 207),
            CLASS_VEGETATION: (179, 222, 193),
            CLASS_DESERT:     (255, 218, 233),
            CLASS_URBAN:      (253, 213, 189),
            CLASS_BARE_EARTH: (202, 178, 214),
        },
    },
    {
        "name": "Earth Tones",
        "colors": {
            CLASS_SNOW:       (230, 225, 220),
            CLASS_WATER:      (72, 99, 119),
            CLASS_VEGETATION: (107, 112, 92),
            CLASS_DESERT:     (193, 154, 107),
            CLASS_URBAN:      (159, 143, 122),
            CLASS_BARE_EARTH: (139, 119, 101),
        },
    },
    {
        "name": "Sunset",
        "colors": {
            CLASS_SNOW:       (255, 228, 196),
            CLASS_WATER:      (25, 25, 112),
            CLASS_VEGETATION: (220, 80, 50),
            CLASS_DESERT:     (255, 215, 0),
            CLASS_URBAN:      (255, 165, 0),
            CLASS_BARE_EARTH: (178, 34, 34),
        },
    },
    {
        "name": "Nord",
        "colors": {
            CLASS_SNOW:       (236, 239, 244),
            CLASS_WATER:      (94, 129, 172),
            CLASS_VEGETATION: (163, 190, 140),
            CLASS_DESERT:     (235, 203, 139),
            CLASS_URBAN:      (216, 222, 233),
            CLASS_BARE_EARTH: (76, 86, 106),
        },
    },
    {
        "name": "Solarized",
        "colors": {
            CLASS_SNOW:       (253, 246, 227),
            CLASS_WATER:      (38, 139, 210),
            CLASS_VEGETATION: (133, 153, 0),
            CLASS_DESERT:     (181, 137, 0),
            CLASS_URBAN:      (101, 123, 131),
            CLASS_BARE_EARTH: (88, 110, 117),
        },
    },
    {
        "name": "Retro 70s",
        "colors": {
            CLASS_SNOW:       (245, 222, 179),
            CLASS_WATER:      (47, 79, 79),
            CLASS_VEGETATION: (85, 107, 47),
            CLASS_DESERT:     (205, 133, 63),
            CLASS_URBAN:      (210, 105, 30),
            CLASS_BARE_EARTH: (139, 69, 19),
        },
    },
    {
        "name": "Vaporwave",
        "colors": {
            CLASS_SNOW:       (255, 255, 255),
            CLASS_WATER:      (0, 255, 255),
            CLASS_VEGETATION: (255, 0, 255),
            CLASS_DESERT:     (255, 105, 180),
            CLASS_URBAN:      (75, 0, 130),
            CLASS_BARE_EARTH: (30, 0, 50),
        },
    },
    {
        "name": "Ocean",
        "colors": {
            CLASS_SNOW:       (234, 237, 237),
            CLASS_WATER:      (0, 48, 73),
            CLASS_VEGETATION: (0, 168, 150),
            CLASS_DESERT:     (214, 202, 175),
            CLASS_URBAN:      (115, 169, 194),
            CLASS_BARE_EARTH: (73, 88, 103),
        },
    },
    {
        "name": "Forest",
        "colors": {
            CLASS_SNOW:       (210, 210, 200),
            CLASS_WATER:      (28, 62, 82),
            CLASS_VEGETATION: (30, 80, 30),
            CLASS_DESERT:     (150, 120, 60),
            CLASS_URBAN:      (92, 64, 51),
            CLASS_BARE_EARTH: (60, 45, 30),
        },
    },
    {
        "name": "Candy",
        "colors": {
            CLASS_SNOW:       (255, 250, 250),
            CLASS_WATER:      (65, 105, 225),
            CLASS_VEGETATION: (50, 205, 50),
            CLASS_DESERT:     (255, 215, 0),
            CLASS_URBAN:      (255, 99, 71),
            CLASS_BARE_EARTH: (218, 112, 214),
        },
    },
]
# fmt: on


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch a random satellite image and recolor with an art palette."
    )
    parser.add_argument(
        "--area",
        type=float,
        required=True,
        help="Geographic area to capture in kilometers (e.g., 5 for 5km x 5km).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for reproducibility.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output filename. Defaults to output_<lat>_<lon>.png.",
    )
    args = parser.parse_args()
    if args.area <= 0:
        parser.error("--area must be a positive number.")
    return args


def random_point(rng: random.Random) -> tuple[float, float]:
    """Generate a uniformly distributed random point on Earth's surface."""
    lat = math.degrees(math.asin(rng.uniform(-1, 1)))
    lon = rng.uniform(-180, 180)
    return round(lat, 6), round(lon, 6)


def area_km_to_zoom(lat: float, area_km: float, image_px: int = 640) -> int:
    """Convert a geographic area (km) to a Google Maps zoom level."""
    desired_m_per_px = (area_km * 1000) / image_px
    equator_m_per_px = 156543.03392
    lat_factor = math.cos(math.radians(lat))

    if lat_factor < 1e-10:
        logger.warning("Very high latitude (%.2f), clamping zoom to 0.", lat)
        return 0

    zoom = math.log2((equator_m_per_px * lat_factor) / desired_m_per_px)
    zoom = int(math.floor(zoom))
    zoom = max(0, min(20, zoom))

    actual_m_per_px = equator_m_per_px * lat_factor / (2**zoom)
    actual_area_km = (actual_m_per_px * image_px) / 1000
    logger.info(
        "Zoom %d → actual area: %.1f km (requested %.1f km)", zoom, actual_area_km, area_km
    )
    return zoom


def fetch_satellite_image(lat: float, lon: float, zoom: int, api_key: str) -> Image.Image:
    """Fetch a satellite image from the Google Maps Static API."""
    url = "https://maps.googleapis.com/maps/api/staticmap"
    params = {
        "center": f"{lat},{lon}",
        "zoom": zoom,
        "size": "640x640",
        "maptype": "satellite",
        "key": api_key,
    }

    logger.info("Fetching satellite image for (%.6f, %.6f) at zoom %d...", lat, lon, zoom)
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()

    image = Image.open(io.BytesIO(response.content)).convert("RGB")
    logger.info("Received %dx%d image.", image.width, image.height)
    return image


def classify_pixels(image: Image.Image) -> np.ndarray:
    """Classify each pixel into a thematic land-cover category using HSV thresholds."""
    hsv_image = image.convert("HSV")
    hsv = np.array(hsv_image)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]

    # Start with everything as bare earth, then overwrite in reverse priority order
    classes = np.full(h.shape, CLASS_BARE_EARTH, dtype=np.uint8)

    # Urban (lowest named priority) — low saturation, medium brightness
    classes[(s < 40) & (v >= 60) & (v < 200)] = CLASS_URBAN

    # Desert/Sand — yellow-tan hues
    classes[(h >= 15) & (h <= 50) & (s >= 30) & (s <= 180) & (v >= 120)] = CLASS_DESERT

    # Vegetation — green hues
    classes[(h >= 50) & (h <= 140) & (s >= 30) & (v >= 20) & (v <= 220)] = CLASS_VEGETATION

    # Water — blue hues
    classes[(h >= 140) & (h <= 200) & (s >= 30) & (v >= 20) & (v <= 200)] = CLASS_WATER

    # Snow/Ice (highest priority) — very low saturation, very bright
    classes[(s < 30) & (v >= 200)] = CLASS_SNOW

    total = classes.size
    for idx, name in CLASS_NAMES.items():
        count = np.sum(classes == idx)
        logger.info("  %-15s %5.1f%%", name, 100 * count / total)

    return classes


def recolor_image(classes: np.ndarray, palette: dict) -> Image.Image:
    """Map the classification array to an RGB image using the selected palette."""
    height, width = classes.shape
    output = np.zeros((height, width, 3), dtype=np.uint8)
    for class_idx, color in palette["colors"].items():
        output[classes == class_idx] = color
    return Image.fromarray(output, "RGB")


def save_with_metadata(
    image: Image.Image,
    output_path: str,
    lat: float,
    lon: float,
    area_km: float,
    zoom: int,
    palette_name: str,
) -> None:
    """Save the image as PNG with embedded coordinate and palette metadata."""
    metadata = PngInfo()
    metadata.add_text("latitude", str(lat))
    metadata.add_text("longitude", str(lon))
    metadata.add_text("area_km", str(area_km))
    metadata.add_text("zoom_level", str(zoom))
    metadata.add_text("palette", palette_name)
    metadata.add_text("generator", "google-getter")

    image.save(output_path, "PNG", pnginfo=metadata)
    logger.info("Saved: %s", output_path)


def main() -> None:
    args = parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    load_dotenv()
    api_key = os.environ.get("GOOGLE_MAPS_API_KEY")
    if not api_key:
        logger.error("GOOGLE_MAPS_API_KEY not found. Set it in .env or environment.")
        sys.exit(1)

    rng = random.Random(args.seed)

    lat, lon = random_point(rng)
    logger.info("Random point: (%.6f, %.6f)", lat, lon)

    zoom = area_km_to_zoom(lat, args.area)

    satellite_img = fetch_satellite_image(lat, lon, zoom, api_key)

    logger.info("Classifying pixels...")
    classes = classify_pixels(satellite_img)

    palette = rng.choice(PALETTES)
    logger.info("Selected palette: %s", palette["name"])

    recolored = recolor_image(classes, palette)

    output_path = args.output or f"output_{lat}_{lon}.png"
    save_with_metadata(recolored, output_path, lat, lon, args.area, zoom, palette["name"])

    logger.info("Done! Coordinates: (%.6f, %.6f), Palette: %s", lat, lon, palette["name"])


if __name__ == "__main__":
    main()
