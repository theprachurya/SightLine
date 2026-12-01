"""Deterministic synthetic dashcam scenario generator for headless/webcam-free demos."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal
import cv2
import numpy as np
from app.cv.detector import Detection

ScenarioId = Literal["highway_cut_in", "crosswalk_pedestrian", "blind_spot_merge"]

SCENARIO_META: dict[ScenarioId, dict[str, str]] = {
    "highway_cut_in": {
        "title": "Highway Cut-In",
        "description": "Vehicle merges across left blind spot and decelerates rapidly ahead.",
    },
    "crosswalk_pedestrian": {
        "title": "Crosswalk Pedestrian",
        "description": "Pedestrian crosses from right curb while lead sedan slows.",
    },
    "blind_spot_merge": {
        "title": "Blind-Spot Merge",
        "description": "Fast motorcycle approaches along the right blind-spot zone.",
    },
}


@dataclass(frozen=True)
class SyntheticActor:
    label: str
    confidence: float
    box: tuple[int, int, int, int]
    color_bgr: tuple[int, int, int]


def _scenario_actors(scenario: ScenarioId, k: int, n_frames: int = 48) -> list[SyntheticActor]:
    t = k / max(n_frames - 1, 1)

    if scenario == "highway_cut_in":
        # Car cuts in from left blind-spot zone toward center while growing closer
        cx = int(95 + 225 * min(1.0, t * 1.15))
        w = int(68 + 115 * (t ** 1.1))
        h = int(w * 0.68)
        y2 = int(225 + 110 * t)
        lead_x = 460
        lead_w = int(52 + 24 * t)
        lead_y2 = int(205 + 20 * t)
        return [
            SyntheticActor("car", 0.93, (cx - w // 2, y2 - h, cx + w // 2, y2), (59, 130, 246)),
            SyntheticActor("truck", 0.86, (lead_x - lead_w // 2, lead_y2 - int(lead_w * 0.8), lead_x + lead_w // 2, lead_y2), (200, 160, 60)),
        ]

    if scenario == "crosswalk_pedestrian":
        # Pedestrian moves right-to-center near crosswalk while braking car slows ahead
        ped_cx = int(540 - 210 * t)
        ped_h = int(85 + 65 * t)
        ped_w = int(ped_h * 0.42)
        ped_y2 = int(265 + 75 * t)
        car_w = int(75 + 50 * t)
        car_y2 = int(215 + 55 * t)
        return [
            SyntheticActor("pedestrian", 0.91, (ped_cx - ped_w // 2, ped_y2 - ped_h, ped_cx + ped_w // 2, ped_y2), (0, 165, 255)),
            SyntheticActor("car", 0.88, (250 - car_w // 2, car_y2 - int(car_w * 0.65), 250 + car_w // 2, car_y2), (220, 130, 70)),
        ]

    # blind_spot_merge: fast motorcycle hugging right blind spot + center SUV receding
    moto_cx = int(565 - 35 * np.sin(t * np.pi))
    moto_w = int(48 + 72 * t)
    moto_h = int(moto_w * 1.05)
    moto_y2 = int(240 + 100 * t)
    suv_w = int(85 - 20 * t)
    suv_y2 = int(235 - 15 * t)
    return [
        SyntheticActor("motorcycle", 0.90, (moto_cx - moto_w // 2, moto_y2 - moto_h, moto_cx + moto_w // 2, moto_y2), (200, 80, 200)),
        SyntheticActor("car", 0.87, (300 - suv_w // 2, suv_y2 - int(suv_w * 0.68), 300 + suv_w // 2, suv_y2), (100, 180, 110)),
    ]


class SyntheticScenarioDetector:
    """Deterministic detector synced with generated synthetic video frames (no model weights needed)."""

    conf = 0.4

    def __init__(self, scenario: ScenarioId, n_frames: int = 48):
        self.scenario = scenario
        self.n_frames = n_frames
        self.frame_idx = 0

    def detect(self, frame: np.ndarray) -> list[Detection]:
        actors = _scenario_actors(self.scenario, min(self.frame_idx, self.n_frames - 1), self.n_frames)
        self.frame_idx += 1
        return [Detection(a.label, a.confidence, a.box) for a in actors]


def render_synthetic_video(scenario: ScenarioId, path: Path, n_frames: int = 48, fps: int = 16) -> Path:
    """Render an authentic textured dashcam synthetic MP4 scene so optical flow tracks realistic motion."""
    rng = np.random.default_rng(abs(hash(scenario)) % (2 ** 31))
    car_tex = rng.integers(35, 220, (96, 96, 3), dtype=np.uint8)
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (640, 360))
    try:
        for k in range(n_frames):
            frame = np.full((360, 640, 3), (44, 48, 56), dtype=np.uint8)
            # Horizon sky gradient + road trapezoid
            frame[:145, :] = (76, 86, 102)
            road_pts = np.array([[220, 145], [420, 145], [640, 360], [0, 360]], dtype=np.int32)
            cv2.fillPoly(frame, [road_pts], (56, 58, 64))
            # Moving lane dashes so background has natural parallax cue
            dash_offset = (k * 14) % 48
            for dy in range(155 + dash_offset, 360, 48):
                cv2.line(frame, (320, dy), (320, min(359, dy + 22)), (215, 215, 215), 3)

            for actor in _scenario_actors(scenario, k, n_frames):
                x1, y1, x2, y2 = actor.box
                x1, y1 = max(0, x1), max(0, y1)
                x2, y2 = min(639, x2), min(359, y2)
                if x2 > x1 + 4 and y2 > y1 + 4:
                    patch = cv2.resize(car_tex, (x2 - x1, y2 - y1))
                    tinted = cv2.addWeighted(patch, 0.55, np.full_like(patch, actor.color_bgr), 0.45, 0)
                    frame[y1:y2, x1:x2] = tinted
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (235, 235, 235), 1)
            vw.write(frame)
    finally:
        vw.release()
    return path
