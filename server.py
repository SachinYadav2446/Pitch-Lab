import os
import time
import uuid
import cv2
import numpy as np
import pandas as pd
from typing import Dict, Any

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

import torch
from trackers import Tracker
from camera_movement_estimator import CameraMovementEstimator
from view_transformer import ViewTransformer
from team_assigner import TeamAssigner
from player_ball_assigner import PlayerBallAssigner
from speed_and_distance_estimator import SpeedAndDistance_Estimator
from event_detector import TacticalEventDetector
from reid import PlayerReIdentifier
from tactical_analytics import MatchIntelligenceAnalyzer

app = FastAPI(
    title="PitchVision AI - Neural Football Analytics API",
    description="Football Video Intelligence backend powered by fine-tuned YOLOv8x, Supervision ByteTrack, Lucas-Kanade Optical Flow, and K-Means Team Clustering.",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
MODELS_DIR = os.path.join(BASE_DIR, "models")
DATA_DIR = os.path.join(BASE_DIR, "data")

os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(OUTPUTS_DIR, exist_ok=True)

app.mount("/outputs", StaticFiles(directory=OUTPUTS_DIR), name="outputs")

jobs_db: Dict[str, Dict[str, Any]] = {}


def get_compute_device() -> str:
    return "cuda:0" if torch.cuda.is_available() else "cpu"


def get_default_model_path() -> str:
    best_pt = os.path.join(MODELS_DIR, "best.pt")
    if os.path.exists(best_pt):
        return best_pt
    return os.path.join(BASE_DIR, "yolov8n.pt")


def evaluate_shot_type(frame: np.ndarray, player_tracks: dict) -> dict:
    """
    Checks green pitch ratio and player bounding box scale to detect close-ups or non-tactical cuts.
    """
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (320, 180))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, np.array([30, 35, 35]), np.array([90, 255, 255]))
    green_ratio = float(np.count_nonzero(mask)) / (320 * 180)

    frame_area = w * h
    has_oversized = any(
        ((t["bbox"][2] - t["bbox"][0]) * (t["bbox"][3] - t["bbox"][1])) > (frame_area * 0.16)
        for t in player_tracks.values()
    )

    if has_oversized:
        return {"shot_type": "close_up", "is_tactical": False, "green_ratio": round(green_ratio, 3), "label": "CLOSE-UP / REACTION (RADAR PAUSED)"}
    if green_ratio < 0.35:
        return {"shot_type": "cut_or_replay", "is_tactical": False, "green_ratio": round(green_ratio, 3), "label": "NON-TACTICAL CUT / REPLAY"}
    if green_ratio < 0.48 and len(player_tracks) < 4:
        return {"shot_type": "close_up", "is_tactical": False, "green_ratio": round(green_ratio, 3), "label": "TIGHT ANGLE (RADAR PAUSED)"}
    return {"shot_type": "tactical", "is_tactical": True, "green_ratio": round(green_ratio, 3), "label": "TACTICAL BROADCAST FEED (VALIDATED)"}


@app.get("/api/health")
def health_check():
    cuda_avail = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if cuda_avail else "CPU (Standard)"
    best_pt = os.path.join(MODELS_DIR, "best.pt")
    yolo_present = os.path.exists(best_pt) or os.path.exists(os.path.join(BASE_DIR, "yolov8n.pt"))

    return {
        "status": "online",
        "device": get_compute_device(),
        "gpu_name": gpu_name,
        "cuda_available": cuda_avail,
        "yolo_weights_loaded": yolo_present,
        "model": "YOLOv8x-Football (best.pt)" if os.path.exists(best_pt) else "yolov8n.pt",
        "active_jobs": len(jobs_db)
    }


def process_video_task(job_id: str, video_path: str, max_frames: int, conf_thresh: float, model_name: str):
    """
    Background worker running the football_analysis_yolo pipeline:
    YOLOv8x + Supervision ByteTrack -> Lucas-Kanade Camera Movement -> ViewTransformer ->
    Ball Interpolation -> Speed & Distance -> K-Means Team Assignment -> Ball Possession.
    """
    job = jobs_db[job_id]
    job["status"] = "processing"
    job["started_at"] = time.time()

    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Could not open video file: {video_path}")

        total_video_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        if fps <= 0 or np.isnan(fps):
            fps = 25.0

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        frames_to_process = min(max_frames, total_video_frames) if total_video_frames > 0 else max_frames
        frames = []
        while len(frames) < frames_to_process:
            ret, frame = cap.read()
            if not ret or frame is None:
                break
            frames.append(frame)
        cap.release()

        if len(frames) == 0:
            raise ValueError("Video contains 0 readable frames.")

        actual_frames = len(frames)
        job["total_frames"] = actual_frames
        job["fps"] = round(fps, 1)
        job["resolution"] = f"{width}x{height}"

        start_proc_time = time.time()
        resolved_model = model_name if (model_name and os.path.exists(model_name)) else get_default_model_path()
        model_stem = os.path.splitext(os.path.basename(resolved_model))[0]

        # 1. Detection & ByteTrack Tracking (0% -> 75% progress)
        stubs_dir = os.path.join(BASE_DIR, "stubs")
        os.makedirs(stubs_dir, exist_ok=True)
        video_stem = os.path.splitext(os.path.basename(video_path))[0]
        track_stub = os.path.join(stubs_dir, f"{video_stem}_{model_stem}_{actual_frames}_tracks.pkl")
        cam_stub = os.path.join(stubs_dir, f"{video_stem}_{actual_frames}_cam.pkl")

        tracker = Tracker(resolved_model, frame_rate=fps, conf_thresh=conf_thresh)

        def on_yolo_progress(done, total):
            elapsed = time.time() - start_proc_time
            job["current_frame"] = done
            job["progress"] = round((done / max(total, 1)) * 75.0, 1)
            job["processing_fps"] = round(done / max(elapsed, 0.001), 1)

        tracks = tracker.get_object_tracks(frames, read_from_stub=True, stub_path=track_stub, progress_callback=on_yolo_progress)

        # Appearance + Spatiotemporal Player Re-Identification (merge broken tracklets)
        reid_engine = PlayerReIdentifier(fps=fps, sim_threshold=0.78, max_gap_sec=6.0)
        tracks["players"], reid_stats = reid_engine.reidentify_tracks(frames, tracks["players"])

        # Interpolate missing ball detections BEFORE position & homography transforms
        tracks["ball"] = tracker.interpolate_ball_positions(tracks["ball"])
        tracker.add_position_to_tracks(tracks)

        # 2. Optical Flow Camera Movement Estimation (75% -> 82%)
        camera_movement_estimator = CameraMovementEstimator(frames[0])
        camera_movement_per_frame = camera_movement_estimator.get_camera_movement(frames, read_from_stub=True, stub_path=cam_stub)
        camera_movement_estimator.add_adjust_positions_to_tracks(tracks, camera_movement_per_frame)
        job["progress"] = 82.0

        # 3. Dynamic Per-Frame Perspective View Transformation (82% -> 86%)
        view_transformer = ViewTransformer(frame_w=width, frame_h=height)
        per_frame_frustums, per_frame_calib = view_transformer.add_transformed_position_to_tracks(
            tracks,
            frames=frames,
            camera_movement_per_frame=camera_movement_per_frame
        )
        job["progress"] = 86.0

        # 5. Speed & Distance Estimation
        speed_and_distance_estimator = SpeedAndDistance_Estimator(frame_rate=fps)
        speed_and_distance_estimator.add_speed_and_distance_to_tracks(tracks)
        job["progress"] = 90.0

        # 6. K-Means Team Assignment with majority voting
        team_assigner = TeamAssigner()
        team_assigner.assign_team_color(frames, tracks["players"])
        team_assigner.assign_player_teams(frames, tracks["players"])

        for frame_num, player_track in enumerate(tracks["players"]):
            for player_id, track in player_track.items():
                team = team_assigner.get_player_team(frames[frame_num], track["bbox"], player_id)
                tracks["players"][frame_num][player_id]["team"] = team
                tracks["players"][frame_num][player_id]["team_color"] = team_assigner.team_colors.get(team, [217, 4, 41])

        job["progress"] = 95.0

        # 7. Ball Possession Assignment & Telemetry Assembly
        player_assigner = PlayerBallAssigner()
        team_ball_control = []
        telemetry_frames = []
        top_speed_map = {}
        distance_map = {}
        cumulative_cam_x = 0.0

        for frame_num in range(actual_frames):
            player_track = tracks["players"][frame_num]
            ball_dict = tracks["ball"][frame_num]
            referee_dict = tracks["referees"][frame_num]

            ball_bbox = ball_dict.get(1, {}).get("bbox")
            assigned_player = -1
            if ball_bbox is not None and len(ball_bbox) == 4:
                assigned_player = player_assigner.assign_ball_to_player(player_track, ball_bbox)

            if assigned_player != -1 and assigned_player in player_track:
                player_track[assigned_player]["has_ball"] = True
                team_ball_control.append(player_track[assigned_player].get("team", 1))
            else:
                team_ball_control.append(team_ball_control[-1] if team_ball_control else 1)

            # Calculate live possession percentages up to this frame
            tbc_arr = np.array(team_ball_control)
            t1_count = int(np.sum(tbc_arr == 1))
            t2_count = int(np.sum(tbc_arr == 2))
            total_ctrl = max(t1_count + t2_count, 1)
            poss_alpha = round((t1_count / total_ctrl) * 100.0, 1)
            poss_beta = round((t2_count / total_ctrl) * 100.0, 1)

            # Camera pan offset & dynamic frustum from ViewTransformer
            cam_dx, cam_dy = camera_movement_per_frame[frame_num]
            shot_info = evaluate_shot_type(frames[frame_num], player_track)
            camera_frustum = per_frame_frustums[frame_num] if frame_num < len(per_frame_frustums) else view_transformer.get_camera_frustum()
            calib_info = per_frame_calib[frame_num] if frame_num < len(per_frame_calib) else {}

            current_players = []
            for pid, pdata in player_track.items():
                pos_t = pdata.get("position_radar", pdata.get("position_transformed"))
                px = float(np.clip(pos_t[0] if pos_t else 44.0, 0.0, 105.0))
                py = float(np.clip(pos_t[1] if pos_t else 34.0, 0.0, 68.0))
                raw_spd = float(pdata.get("speed", 0.0))
                spd = round(min(raw_spd, 38.0), 1)
                dist = round(float(pdata.get("distance", 0.0)), 1)

                if spd > top_speed_map.get(pid, 0.0):
                    top_speed_map[pid] = spd
                if dist > distance_map.get(pid, 0.0):
                    distance_map[pid] = dist

                current_players.append({
                    "id": int(pid),
                    "team": "alpha" if pdata.get("team", 1) == 1 else "beta",
                    "has_ball": bool(pdata.get("has_ball", False)),
                    "pitch_x": round(px, 2),
                    "pitch_y": round(py, 2),
                    "speed_kmh": spd,
                    "distance_m": dist,
                    "bbox": [round(float(c), 1) for c in pdata["bbox"]]
                })

            ball_telemetry = None
            if ball_bbox is not None and len(ball_bbox) == 4:
                b_pos_t = ball_dict.get(1, {}).get("position_radar", ball_dict.get(1, {}).get("position_transformed"))
                bx_m = float(np.clip(b_pos_t[0] if b_pos_t else 44.0, 0.0, 105.0))
                by_m = float(np.clip(b_pos_t[1] if b_pos_t else 34.0, 0.0, 68.0))
                ball_telemetry = {
                    "bbox": [round(float(c), 1) for c in ball_bbox],
                    "pitch_x": round(bx_m, 2),
                    "pitch_y": round(by_m, 2)
                }

            telemetry_frames.append({
                "time": round(frame_num / fps, 3),
                "frame": frame_num,
                "players": current_players,
                "referees_count": len(referee_dict),
                "ball": ball_telemetry,
                "possession": {"0": poss_alpha, "1": poss_beta},
                "num_players": len(current_players),
                "ball_detected": ball_telemetry is not None,
                "camera_movement": [round(float(cam_dx), 2), round(float(cam_dy), 2)],
                "homography": calib_info,
                "shot_info": shot_info,
                "camera_frustum": [[round(pt[0], 2), round(pt[1], 2)] for pt in camera_frustum]
            })

        # 8. Tactical Event Detection (Passes, Turnovers, Sprints)
        event_detector = TacticalEventDetector(sprint_threshold_kmh=21.0, sprint_cooldown_sec=1.5)
        event_report = event_detector.detect_events(telemetry_frames)

        # 9. Advanced Match Intelligence (Line Height, Pressing, xT, Workload Zones, Pass Chains)
        intel_analyzer = MatchIntelligenceAnalyzer()
        tactical_summary = intel_analyzer.analyze(telemetry_frames, event_report["events"])

        # 9. Render Annotated MP4 Video + Preview JPG
        preview_rel_path = None
        annotated_video_url = None
        if actual_frames > 0:
            tbc_np = np.array(team_ball_control)
            annotated_gen = tracker.draw_annotations(frames, tracks, tbc_np)
            annotated_gen = camera_movement_estimator.draw_camera_movement(annotated_gen, camera_movement_per_frame)
            annotated_gen = speed_and_distance_estimator.draw_speed_and_distance(annotated_gen, tracks)

            video_filename = f"annotated_{job_id}.mp4"
            video_out_path = os.path.join(OUTPUTS_DIR, video_filename)
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            writer = cv2.VideoWriter(video_out_path, fourcc, fps, (width, height))

            last_annotated = None
            for ann_frame in annotated_gen:
                writer.write(ann_frame)
                last_annotated = ann_frame
            writer.release()
            annotated_video_url = f"/outputs/{video_filename}"

            if last_annotated is not None:
                preview_filename = f"preview_{job_id}.jpg"
                preview_path = os.path.join(OUTPUTS_DIR, preview_filename)
                cv2.imwrite(preview_path, last_annotated)
                preview_rel_path = f"/outputs/{preview_filename}"

        top_speeds = sorted(
            [{"player_id": f"Player #{pid}", "top_speed_kmh": spd} for pid, spd in top_speed_map.items() if spd > 0],
            key=lambda x: x["top_speed_kmh"],
            reverse=True
        )[:10]

        distances = sorted(
            [{"player_id": f"Player #{pid}", "distance_m": dist} for pid, dist in distance_map.items() if dist > 0],
            key=lambda x: x["distance_m"],
            reverse=True
        )[:10]

        final_poss = telemetry_frames[-1]["possession"] if telemetry_frames else {"0": 50.0, "1": 50.0}

        job["status"] = "completed"
        job["completed_at"] = time.time()
        job["current_frame"] = actual_frames
        job["progress"] = 100.0
        job["result"] = {
            "total_frames_processed": actual_frames,
            "duration_sec": round(actual_frames / fps, 2),
            "fps": fps,
            "resolution": f"{width}x{height}",
            "preview_url": preview_rel_path,
            "annotated_video_url": annotated_video_url,
            "possession": final_poss,
            "top_speeds": top_speeds,
            "distances": distances,
            "events": event_report["events"],
            "event_summary": event_report["summary"],
            "reid_stats": reid_stats,
            "tactical_summary": tactical_summary
        }
        job["telemetry"] = telemetry_frames

    except Exception as e:
        import traceback
        traceback.print_exc()
        job["status"] = "failed"
        job["error"] = str(e)
    finally:
        if job.get("is_temp") and os.path.exists(video_path):
            try:
                os.remove(video_path)
            except Exception:
                pass


@app.post("/api/analyze")
async def analyze_match_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    max_frames: int = Form(45),
    conf_thresh: float = Form(0.15),
    model_name: str = Form("")
):
    job_id = f"job_{uuid.uuid4().hex[:10]}"
    file_ext = os.path.splitext(file.filename)[1].lower() or ".mp4"
    saved_filename = f"{job_id}{file_ext}"
    saved_path = os.path.join(UPLOADS_DIR, saved_filename)

    with open(saved_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)

    jobs_db[job_id] = {
        "job_id": job_id,
        "filename": file.filename,
        "status": "queued",
        "progress": 0.0,
        "current_frame": 0,
        "total_frames": max_frames,
        "created_at": time.time(),
        "is_temp": False,
        "error": None
    }

    background_tasks.add_task(
        process_video_task,
        job_id=job_id,
        video_path=saved_path,
        max_frames=max_frames,
        conf_thresh=conf_thresh,
        model_name=model_name
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "filename": file.filename,
        "message": "Video accepted. Processing initialized via Football YOLO Intelligence pipeline."
    }


@app.post("/api/analyze-demo")
async def analyze_demo_match(
    background_tasks: BackgroundTasks,
    clip_name: str = Form("bundesliga_demo.mp4"),
    max_frames: int = Form(45),
    conf_thresh: float = Form(0.15),
    model_name: str = Form("")
):
    clip_map = {
        "bundesliga_demo.mp4": os.path.join(DATA_DIR, "test.mp4"),
        "match_broadcast_demo.mp4": os.path.join(BASE_DIR, "match_broadcast_demo.mp4"),
        "match_clip_2.mp4": os.path.join(BASE_DIR, "match_clip_2.mp4"),
        "sample_match.mp4": os.path.join(BASE_DIR, "sample_match.mp4"),
    }

    target_clip = clip_name if clip_name in clip_map else "bundesliga_demo.mp4"
    sample_path = clip_map[target_clip]

    if not os.path.exists(sample_path):
        sample_path = os.path.join(BASE_DIR, "match_broadcast_demo.mp4")
        target_clip = "match_broadcast_demo.mp4"

    if not os.path.exists(sample_path):
        raise HTTPException(status_code=404, detail=f"Demo match {target_clip} not found on server.")

    job_id = f"demo_{uuid.uuid4().hex[:8]}"
    jobs_db[job_id] = {
        "job_id": job_id,
        "filename": target_clip,
        "status": "queued",
        "progress": 0.0,
        "current_frame": 0,
        "total_frames": max_frames,
        "created_at": time.time(),
        "is_temp": False,
        "error": None
    }

    background_tasks.add_task(
        process_video_task,
        job_id=job_id,
        video_path=sample_path,
        max_frames=max_frames,
        conf_thresh=conf_thresh,
        model_name=model_name
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "filename": target_clip,
        "message": f"Demo video ({target_clip}) queued for Football YOLO Intelligence analysis."
    }


@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    job = jobs_db[job_id]
    response = {
        "job_id": job["job_id"],
        "filename": job.get("filename", ""),
        "status": job["status"],
        "progress": job.get("progress", 0.0),
        "current_frame": job.get("current_frame", 0),
        "total_frames": job.get("total_frames", 0),
        "processing_fps": job.get("processing_fps", 0.0),
        "error": job.get("error", None)
    }

    if job["status"] == "completed":
        response["result"] = job.get("result", {})

    return response


@app.get("/api/jobs/{job_id}/telemetry")
def get_job_telemetry(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    job = jobs_db[job_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job {job_id} is still {job['status']}.")

    return job.get("telemetry", [])


@app.get("/api/jobs/{job_id}/csv")
def download_job_csv(job_id: str):
    if job_id not in jobs_db:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found.")

    job = jobs_db[job_id]
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job {job_id} is not completed yet.")

    telemetry = job.get("telemetry", [])
    rows = []
    for frame_data in telemetry:
        t = frame_data.get("time", 0.0)
        f_idx = frame_data.get("frame", 0)
        for p in frame_data.get("players", []):
            rows.append({
                "time_sec": t,
                "frame_idx": f_idx,
                "player_id": p.get("id"),
                "team": p.get("team"),
                "pitch_x_m": p.get("pitch_x"),
                "pitch_y_m": p.get("pitch_y"),
                "speed_kmh": p.get("speed_kmh"),
                "distance_m": p.get("distance_m", 0.0)
            })

    df = pd.DataFrame(rows)
    csv_string = df.to_csv(index=False)

    return Response(
        content=csv_string,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=pitchvision_{job_id}.csv"}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8002, reload=True)
