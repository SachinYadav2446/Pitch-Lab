import React from 'react';
import {
  Cpu, Radio, Compass, Users, Activity, Download,
  Upload, ArrowRight, Eye, ShieldCheck, BarChart3
} from 'lucide-react';

const PIPELINE_STEPS = [
  {
    step: '01',
    title: 'YOLOv8x Football Detection',
    module: 'models/best.pt',
    desc: 'Fine-tuned 4-class detector separating players, goalkeepers, referees, and the match ball at frame level.',
    icon: Eye
  },
  {
    step: '02',
    title: 'ByteTrack & Ball Interpolation',
    module: 'trackers/tracker.py',
    desc: 'Supervision ByteTrack preserves persistent player IDs through occlusions while Pandas interpolates missed ball frames.',
    icon: Cpu
  },
  {
    step: '03',
    title: 'Optical Flow Pan Compensation',
    module: 'camera_movement_estimator',
    desc: 'Lucas-Kanade sparse optical flow measures broadcast camera pan (dx, dy) so camera motion never inflates player speeds.',
    icon: Compass
  },
  {
    step: '04',
    title: 'K-Means Jersey Clustering',
    module: 'team_assigner',
    desc: 'Unsupervised HSV/RGB shirt clustering with multi-frame majority voting assigns Team Alpha vs Team Beta automatically.',
    icon: Users
  },
  {
    step: '05',
    title: '2D Homography & Camera FOV',
    module: 'view_transformer',
    desc: 'Projects pixel foot positions onto a 105m x 68m FIFA pitch plane with a live CAMERA FOV frustum and Shot Gatekeeper.',
    icon: Radio
  },
  {
    step: '06',
    title: 'Kinematics, Voronoi & Export',
    module: 'speed_and_distance_estimator',
    desc: 'Computes real-time speed (km/h), distance (m), nearest-foot ball control %, Voronoi dominance, and CSV/JSON exports.',
    icon: Download
  }
];

const USER_PERSONAS = [
  {
    role: 'Tactical Analysts & Coaches',
    input: '10–30s Elevated Broadcast Phase',
    output: '2D Radar + Voronoi Space Control + Offside Line',
    icon: Compass
  },
  {
    role: 'Sports Scientists & Fitness Staff',
    input: 'Match Clip (MP4 / MOV / WEBM)',
    output: 'Per-Player Speed (km/h), Distance (m) & CSV Logs',
    icon: Activity
  },
  {
    role: 'Scouts & Performance Studios',
    input: 'Pre-loaded Demo or Custom Match Feed',
    output: 'Frame-by-Frame JSON Telemetry & Possession Split',
    icon: BarChart3
  }
];

export default function ProjectShowcase({ onLaunchStudio }) {
  return (
    <section
      id="project-pipeline"
      style={{
        backgroundColor: '#250201',
        backgroundImage: 'linear-gradient(180deg, #300403 0%, #200201 100%)',
        color: '#FFF6EB',
        padding: '72px 28px',
        borderTop: '1px solid rgba(232, 210, 181, 0.2)',
        borderBottom: '1px solid rgba(232, 210, 181, 0.2)'
      }}
    >
      <div style={{ maxWidth: '1320px', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '56px' }}>

        {/* Header */}
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: '20px' }}>
          <div style={{ maxWidth: '700px' }}>
            <div style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              backgroundColor: 'rgba(232, 210, 181, 0.12)',
              border: '1px solid rgba(232, 210, 181, 0.3)',
              borderRadius: '20px',
              padding: '4px 12px',
              fontSize: '0.68rem',
              fontWeight: 800,
              letterSpacing: '0.08em',
              color: 'var(--cream-beige)',
              marginBottom: '14px'
            }}>
              <ShieldCheck size={12} />
              <span>END-TO-END COMPUTER VISION ARCHITECTURE</span>
            </div>

            <h2 style={{
              fontFamily: 'Space Grotesk, sans-serif',
              fontSize: 'clamp(1.9rem, 3.2vw, 2.7rem)',
              fontWeight: 800,
              letterSpacing: '-0.03em',
              lineHeight: 1.12,
              margin: '0 0 12px 0',
              color: '#FFF6EB'
            }}>
              Broadcast Footage In. <span style={{ color: 'var(--cream-beige)' }}>Tactical Telemetry Out.</span>
            </h2>

            <p style={{
              margin: 0,
              fontSize: '0.95rem',
              lineHeight: 1.6,
              color: 'rgba(232, 210, 181, 0.85)'
            }}>
              PitchVision combines a fine-tuned YOLOv8x football detector, Supervision ByteTrack, Lucas-Kanade optical flow, and planar homography to turn standard elevated match clips into live 2D tactical radar and physical metrics.
            </p>
          </div>

          <button
            onClick={onLaunchStudio}
            style={{
              backgroundColor: 'var(--cream-beige)',
              color: 'var(--burgundy-deep)',
              border: 'none',
              borderRadius: '24px',
              padding: '12px 24px',
              fontSize: '0.86rem',
              fontWeight: 800,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              boxShadow: '0 8px 24px rgba(0,0,0,0.35)'
            }}
          >
            <Upload size={15} />
            <span>Try Match Analytics Studio</span>
            <ArrowRight size={15} />
          </button>
        </div>

        {/* 6-Stage Neural Pipeline Grid */}
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
          gap: '16px'
        }}>
          {PIPELINE_STEPS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                style={{
                  backgroundColor: 'rgba(255, 246, 235, 0.04)',
                  border: '1px solid rgba(232, 210, 181, 0.18)',
                  borderRadius: '6px',
                  padding: '20px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '10px'
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <div style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '8px',
                    color: 'var(--cream-beige)',
                    fontFamily: 'monospace',
                    fontSize: '0.72rem',
                    fontWeight: 800
                  }}>
                    <span style={{
                      backgroundColor: 'var(--cream-beige)',
                      color: 'var(--burgundy-deep)',
                      padding: '2px 6px',
                      borderRadius: '3px'
                    }}>
                      {item.step}
                    </span>
                    <span style={{ opacity: 0.75 }}>{item.module}</span>
                  </div>
                  <Icon size={16} color="var(--cream-beige)" style={{ opacity: 0.85 }} />
                </div>

                <h3 style={{
                  margin: 0,
                  fontSize: '1.05rem',
                  fontWeight: 800,
                  color: '#FFF6EB',
                  fontFamily: 'Space Grotesk, sans-serif'
                }}>
                  {item.title}
                </h3>

                <p style={{
                  margin: 0,
                  fontSize: '0.82rem',
                  lineHeight: 1.55,
                  color: 'rgba(232, 210, 181, 0.78)'
                }}>
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>

        {/* Input -> Output & Who It's For */}
        <div style={{
          borderTop: '1px solid rgba(232, 210, 181, 0.15)',
          paddingTop: '36px',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))',
          gap: '16px'
        }}>
          {USER_PERSONAS.map((persona) => {
            const Icon = persona.icon;
            return (
              <div
                key={persona.role}
                style={{
                  backgroundColor: 'rgba(89, 9, 7, 0.45)',
                  border: '1px solid rgba(232, 210, 181, 0.24)',
                  borderRadius: '6px',
                  padding: '18px 20px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--cream-beige)', fontWeight: 800, fontSize: '0.88rem' }}>
                  <Icon size={16} />
                  <span>{persona.role}</span>
                </div>
                <div style={{ fontSize: '0.76rem', color: 'rgba(232, 210, 181, 0.72)' }}>
                  <strong style={{ color: '#FFF6EB' }}>Input:</strong> {persona.input}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'rgba(232, 210, 181, 0.9)' }}>
                  <strong style={{ color: '#4ADE80' }}>Output:</strong> {persona.output}
                </div>
              </div>
            );
          })}
        </div>

      </div>
    </section>
  );
}
