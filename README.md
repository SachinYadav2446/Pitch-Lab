# PitchVision AI — Autonomous Football Tactical & Spatial Analytics

**Broadcast football video in. Synchronized 2D tactical radar, automated match events, and physical kinematics out.**

PitchVision AI is an end-to-end Computer Vision and Deep Learning platform for football match analysis. It processes broadcast match clips using fine-tuned **YOLOv8x** (`player`, `goalkeeper`, `referee`, `ball`), **Supervision ByteTrack**, **Lucas-Kanade Optical Flow**, **HoughLinesP Dynamic Homography**, and **K-Means Jersey Clustering**, serving live interactive telemetry through a **FastAPI** backend and **React + HTML5 Canvas** studio.

---

## Key Capabilities

1. **4-Class Football Detection & ByteTrack (`models/best.pt`, `trackers/tracker.py`)**
   * Detects players, goalkeepers, referees, and the match ball using fine-tuned `YOLOv8x` (`iou=0.45` NMS filtering to eliminate duplicate boxes).
   * Assigns persistent player IDs via **ByteTrack** and recovers occluded ball positions using **Pandas** trajectory interpolation.

2. **Optical Flow Camera Pan Compensation (`camera_movement_estimator/`)**
   * Tracks stadium boundary features via **Lucas-Kanade sparse optical flow** (median feature displacement) to separate camera panning `(dx, dy)` from true player motion.

3. **Dynamic Per-Frame Homography & Shot Gatekeeper (`view_transformer/`)**
   * Detects pitch grass boundaries (`top_row` / `bottom_row`), pitch line angles via `cv2.HoughLinesP`, and opening-frame pitch zone (**Left Box**, **Midfield**, or **Right Box**) to project pixel foot positions onto a **105m × 68m** FIFA pitch plane with a live `CAMERA FOV` frustum.
   * Automatically flags close-ups and replays via green-pitch ratio & bounding-box scale checks, pausing radar projection during non-tactical cuts.

4. **K-Means Jersey Clustering & Ball Control (`team_assigner/`, `player_ball_assigner/`)**
   * Samples central torso crops with multi-frame majority voting to split **Team Alpha vs. Team Beta**.
   * Attributes nearest-foot ball possession and tracks live team ball-control percentages.

5. **Automated Tactical Event Detection (`event_detector/`)**
   * Detects discrete **`PASS`** (teammate transfers with pass distance), **`TURNOVER`** (interceptions), and **`SPRINT`** ($\ge 21\text{ km/h}$) events with clickable timestamps.

6. **Interactive Match Analytics Studio (`frontend/` + `server.py`)**
   * Synchronized 16:9 broadcast video player with toggleable overlays (**BBoxes, Ground Rings, Velocity Vectors, Offside Line, Scanner**).
   * Live **2D Pitch Radar** with dynamic `CAMERA FOV`, **Voronoi** space-control partitioning, player `#ID` tags, and gold ball-carrier ring.
   * **Positional Heatmaps**, **Team Passing Network**, **Speed & Distance Leaderboards**, and 1-click exports (**`MP4`** annotated video, **`CSV`**, **`JSON`**).

---

## Architecture

```mermaid
flowchart LR
    A[Broadcast Video] --> B[YOLOv8x + ByteTrack]
    B --> C[Lucas-Kanade Optical Flow]
    C --> D[Dynamic Homography H-t]
    D --> E[Speed & Distance Estimator]
    B --> F[Pandas Ball Interpolation]
    B --> G[K-Means Team Assigner]
    F --> H[Ball Possession & Event Detector]
    G --> H
    E --> I[FastAPI Telemetry & MP4 Export]
    H --> I
    I --> J[React Studio: Video Overlays + 2D Radar + Heatmaps]
```

---

## Project Structure

```text
cvProject/
├── server.py                         # FastAPI async job server, telemetry & MP4/CSV/JSON API
├── download_assets.py                # Downloads YOLOv8x football weights (models/best.pt) & demo video
├── requirements.txt                  # Python backend dependencies
├── trackers/                         # YOLOv8x detection, ByteTrack, ball interpolation & annotations
├── camera_movement_estimator/        # Lucas-Kanade optical flow pan estimation
├── view_transformer/                 # Dynamic pitch homography, HoughLinesP & CAMERA FOV frustum
├── team_assigner/                    # K-Means torso jersey clustering with majority voting
├── player_ball_assigner/             # Nearest-foot ball ownership assignment
├── speed_and_distance_estimator/     # 0.5s-window velocity (km/h) & cumulative distance (m)
├── event_detector/                   # Automated PASS, TURNOVER & SPRINT event detection
├── utils/                            # Video reader, geometry helpers & fingerprinted stub cache
└── frontend/                         # React + Vite + Framer Motion + HTML5 Canvas Studio UI
    └── src/components/
        ├── Hero.jsx
        ├── ProjectShowcase.jsx       # Scroll-locked 6-stage pipeline walkthrough
        ├── FeatureExplorer.jsx
        ├── StudioPage.jsx            # Upload hub, live video+radar workbench & event/export tabs
        └── TacticalAnalyticsCanvas.jsx # 2D Heatmaps & Passing Network renderer
```

---

## Local Setup

### 1. Backend (Python 3.10+)
```bash
pip install -r requirements.txt
python download_assets.py
python -m uvicorn server:app --host 0.0.0.0 --port 8002
```

### 2. Frontend (Node.js 18+)
```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5174
```

Open **[http://localhost:5174/#studio](http://localhost:5174/#studio)** to upload a match clip or run the pre-loaded broadcast demos.

---

## Deployment Notes

* **Frontend (`frontend/`)**: Deployable to **Vercel** or **Netlify**. Set environment variable `VITE_API_BASE` to your deployed FastAPI backend URL.
* **Backend (`server.py`)**: Deployable via Docker / **Hugging Face Spaces**, **Railway**, **Render**, or GPU cloud (**Modal / RunPod**). Ensure `download_assets.py` runs at build/startup so `models/best.pt` is available.
