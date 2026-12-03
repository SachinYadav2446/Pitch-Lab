import React, { useRef, useState, useEffect } from 'react';
import { motion, useScroll, useTransform, useSpring, useMotionValueEvent } from 'framer-motion';
import {
  Cpu, Radio, Compass, Users, Activity, Download,
  Upload, ArrowRight, Eye, ShieldCheck, BarChart3
} from 'lucide-react';

const PIPELINE_STEPS = [
  {
    step: '01',
    title: 'YOLOv8x Football Detection',
    module: 'models/best.pt',
    metric: '4 Football Classes',
    desc: 'Fine-tuned 4-class detector separating players, goalkeepers, referees, and the match ball at frame level—eliminating referee false-positives.',
    tags: ['Player', 'Goalkeeper', 'Referee', 'Ball'],
    icon: Eye
  },
  {
    step: '02',
    title: 'ByteTrack & Ball Interpolation',
    module: 'trackers/tracker.py',
    metric: 'Persistent IDs + Pandas Fill',
    desc: 'Supervision ByteTrack preserves consistent player IDs through tackles and occlusions while Pandas interpolates missed ball detections smoothly.',
    tags: ['Kalman Filter', 'Zero-ID Flicker', 'Ball Trail'],
    icon: Cpu
  },
  {
    step: '03',
    title: 'Optical Flow Pan Compensation',
    module: 'camera_movement_estimator',
    metric: 'Lucas-Kanade (dx, dy)',
    desc: 'Sparse optical flow tracks stadium boundary features to measure camera panning per frame so tripod movement never inflates player sprint speeds.',
    tags: ['Ego-Motion Removal', 'Multi-Resolution'],
    icon: Compass
  },
  {
    step: '04',
    title: 'K-Means Jersey Clustering',
    module: 'team_assigner',
    metric: 'Multi-Frame Voting',
    desc: 'Unsupervised HSV/RGB upper-jersey clustering with majority voting across frames cleanly separates Team Alpha vs Team Beta kits.',
    tags: ['Auto Kit Split', 'Grass Masking'],
    icon: Users
  },
  {
    step: '05',
    title: '2D Homography & Camera FOV',
    module: 'view_transformer',
    metric: '105m × 68m FIFA Plane',
    desc: 'Projects pixel foot positions onto metric pitch coordinates with a synchronized CAMERA FOV frustum and Shot Gatekeeper for close-ups.',
    tags: ['Perspective Matrix', 'Shot Gatekeeper'],
    icon: Radio
  },
  {
    step: '06',
    title: 'Kinematics, Voronoi & Export',
    module: 'speed_and_distance_estimator',
    metric: 'km/h · m · CSV / JSON',
    desc: 'Computes real-time speed (km/h), cumulative distance (m), nearest-foot ball control %, Voronoi pitch dominance, and downloadable reports.',
    tags: ['Possession %', 'Voronoi Space', 'CSV / JSON'],
    icon: Download
  }
];

const USER_PERSONAS = [
  {
    role: 'Tactical Analysts & Coaches',
    input: '10–30s Elevated Broadcast Phase',
    output: '2D Radar + Voronoi Control + Offside Line',
    icon: Compass
  },
  {
    role: 'Sports Scientists',
    input: 'Match Clip (MP4 / MOV / WEBM)',
    output: 'Speed (km/h), Distance (m) & CSV Logs',
    icon: Activity
  },
  {
    role: 'Scouts & Studios',
    input: 'Demo or Custom Match Feed',
    output: 'Frame-Level JSON Telemetry & Possession',
    icon: BarChart3
  }
];

function PipelineCard({ item, index, total, smoothProgress }) {
  const Icon = item.icon;

  // Focus window for each card as it glides across the viewport
  const center = index / Math.max(total - 1, 1);
  const start = Math.max(0, center - 0.32);
  const end = Math.min(1, center + 0.32);

  const scale = useTransform(smoothProgress, [start, center, end], [0.92, 1.03, 0.92]);
  const opacity = useTransform(smoothProgress, [start, center, end], [0.58, 1, 0.58]);
  const yOffset = useTransform(smoothProgress, [start, center, end], [16, 0, 16]);

  return (
    <motion.div
      style={{
        scale,
        opacity,
        y: yOffset,
        flex: '0 0 380px',
        width: '380px',
        background: 'linear-gradient(160deg, rgba(89, 9, 7, 0.55) 0%, rgba(32, 2, 1, 0.92) 100%)',
        border: '1.5px solid rgba(232, 210, 181, 0.32)',
        borderRadius: '8px',
        padding: '24px',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: '16px',
        boxShadow: '0 20px 45px rgba(0, 0, 0, 0.4)',
        backdropFilter: 'blur(10px)',
        boxSizing: 'border-box'
      }}
    >
      <div>
        {/* Top Row: Step + Module */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: '8px', fontFamily: 'monospace', fontSize: '0.72rem', fontWeight: 800 }}>
            <span style={{
              backgroundColor: 'var(--cream-beige)',
              color: 'var(--burgundy-deep)',
              padding: '3px 8px',
              borderRadius: '3px',
              fontWeight: 900
            }}>
              STAGE {item.step}
            </span>
            <span style={{ color: 'rgba(232, 210, 181, 0.72)' }}>{item.module}</span>
          </div>
          <div style={{
            width: '32px',
            height: '32px',
            borderRadius: '50%',
            backgroundColor: 'rgba(232, 210, 181, 0.12)',
            border: '1px solid rgba(232, 210, 181, 0.25)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center'
          }}>
            <Icon size={15} color="var(--cream-beige)" />
          </div>
        </div>

        {/* Title */}
        <h3 style={{
          margin: '0 0 8px 0',
          fontSize: '1.22rem',
          fontWeight: 800,
          color: '#FFF6EB',
          fontFamily: 'Space Grotesk, sans-serif',
          letterSpacing: '-0.02em'
        }}>
          {item.title}
        </h3>

        {/* Highlight Metric */}
        <div style={{
          display: 'inline-block',
          fontSize: '0.70rem',
          fontFamily: 'monospace',
          fontWeight: 800,
          color: '#4ADE80',
          backgroundColor: 'rgba(74, 222, 128, 0.1)',
          border: '1px solid rgba(74, 222, 128, 0.3)',
          padding: '2px 8px',
          borderRadius: '3px',
          marginBottom: '12px'
        }}>
          {item.metric}
        </div>

        {/* Description */}
        <p style={{
          margin: 0,
          fontSize: '0.84rem',
          lineHeight: 1.58,
          color: 'rgba(232, 210, 181, 0.85)'
        }}>
          {item.desc}
        </p>
      </div>

      {/* Bottom Tags */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', paddingTop: '12px', borderTop: '1px solid rgba(232, 210, 181, 0.14)' }}>
        {item.tags.map((tag) => (
          <span
            key={tag}
            style={{
              fontSize: '0.68rem',
              fontWeight: 700,
              color: 'var(--cream-beige)',
              backgroundColor: 'rgba(232, 210, 181, 0.1)',
              border: '1px solid rgba(232, 210, 181, 0.2)',
              padding: '3px 8px',
              borderRadius: '3px'
            }}
          >
            {tag}
          </span>
        ))}
      </div>
    </motion.div>
  );
}

export default function ProjectShowcase({ onLaunchStudio }) {
  const containerRef = useRef(null);
  const trackRef = useRef(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [scrollDistance, setScrollDistance] = useState(1250);

  useEffect(() => {
    const updateDistance = () => {
      if (trackRef.current) {
        const totalTrackW = trackRef.current.scrollWidth;
        const viewportW = window.innerWidth;
        const dist = Math.max(400, totalTrackW - viewportW + 120);
        setScrollDistance(dist);
      }
    };
    updateDistance();
    window.addEventListener('resize', updateDistance);
    return () => window.removeEventListener('resize', updateDistance);
  }, []);

  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start start', 'end end']
  });

  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 110,
    damping: 24,
    mass: 0.4
  });

  // Track active stage indicator (0..5)
  useMotionValueEvent(smoothProgress, 'change', (latest) => {
    const idx = Math.min(PIPELINE_STEPS.length - 1, Math.max(0, Math.round(latest * (PIPELINE_STEPS.length - 1))));
    setActiveIndex(idx);
  });

  // Pure numeric pixel interpolation so Framer Motion animates smoothly across all 6 cards
  const trackX = useTransform(smoothProgress, [0, 1], [36, -scrollDistance]);
  const progressBarWidth = useTransform(smoothProgress, [0, 1], ['0%', '100%']);

  const jumpToStage = (idx) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    const docTop = window.scrollY + rect.top;
    const scrollable = containerRef.current.offsetHeight - window.innerHeight;
    const targetY = docTop + (idx / (PIPELINE_STEPS.length - 1)) * scrollable;
    window.scrollTo({ top: targetY, behavior: 'smooth' });
  };

  return (
    <section
      id="project-pipeline"
      ref={containerRef}
      style={{
        position: 'relative',
        height: '420vh',
        backgroundColor: '#250201',
        backgroundImage: 'linear-gradient(180deg, #300403 0%, #1E0201 100%)',
        color: '#FFF6EB',
        borderTop: '1px solid rgba(232, 210, 181, 0.2)',
        borderBottom: '1px solid rgba(232, 210, 181, 0.2)'
      }}
    >
      {/* Sticky Pinned Viewport */}
      <div style={{
        position: 'sticky',
        top: 0,
        height: '100vh',
        width: '100%',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: '74px 36px 28px',
        boxSizing: 'border-box'
      }}>
        {/* Top Header + Stage Selector */}
        <div style={{ maxWidth: '1360px', width: '100%', margin: '0 auto', display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'flex-end', gap: '16px' }}>
            <div>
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
                marginBottom: '10px'
              }}>
                <ShieldCheck size={12} />
                <span>SCROLL-LOCKED PIPELINE WALKTHROUGH · STAGE 0{activeIndex + 1} / 06</span>
              </div>

              <h2 style={{
                fontFamily: 'Space Grotesk, sans-serif',
                fontSize: 'clamp(1.7rem, 2.8vw, 2.4rem)',
                fontWeight: 800,
                letterSpacing: '-0.03em',
                lineHeight: 1.1,
                margin: 0,
                color: '#FFF6EB'
              }}>
                Broadcast Footage In. <span style={{ color: 'var(--cream-beige)' }}>Tactical Telemetry Out.</span>
              </h2>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
              {/* Clickable stage dots */}
              <div style={{ display: 'flex', gap: '5px', backgroundColor: 'rgba(0,0,0,0.3)', padding: '4px', borderRadius: '20px', border: '1px solid rgba(232, 210, 181, 0.18)' }}>
                {PIPELINE_STEPS.map((s, idx) => (
                  <button
                    key={s.step}
                    onClick={() => jumpToStage(idx)}
                    style={{
                      backgroundColor: activeIndex === idx ? 'var(--cream-beige)' : 'transparent',
                      color: activeIndex === idx ? 'var(--burgundy-deep)' : 'rgba(232, 210, 181, 0.7)',
                      border: 'none',
                      borderRadius: '16px',
                      padding: '4px 10px',
                      fontSize: '0.68rem',
                      fontFamily: 'monospace',
                      fontWeight: 800,
                      cursor: 'pointer',
                      transition: 'all 0.2s ease'
                    }}
                  >
                    {s.step}
                  </button>
                ))}
              </div>

              <button
                onClick={onLaunchStudio}
                style={{
                  backgroundColor: 'var(--cream-beige)',
                  color: 'var(--burgundy-deep)',
                  border: 'none',
                  borderRadius: '24px',
                  padding: '9px 18px',
                  fontSize: '0.80rem',
                  fontWeight: 800,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '7px',
                  boxShadow: '0 6px 20px rgba(0,0,0,0.35)'
                }}
              >
                <Upload size={13} />
                <span>Launch Studio</span>
                <ArrowRight size={13} />
              </button>
            </div>
          </div>

          {/* Continuous Scroll Progress Bar */}
          <div style={{ width: '100%', height: '3px', backgroundColor: 'rgba(232, 210, 181, 0.14)', borderRadius: '2px', overflow: 'hidden' }}>
            <motion.div
              style={{
                width: progressBarWidth,
                height: '100%',
                backgroundColor: 'var(--cream-beige)',
                boxShadow: '0 0 12px rgba(232, 210, 181, 0.7)'
              }}
            />
          </div>
        </div>

        {/* Horizontal Moving Track (Right -> Left as user scrolls) */}
        <div style={{ width: '100%', display: 'flex', alignItems: 'center', overflow: 'visible', margin: 'auto 0' }}>
          <motion.div
            ref={trackRef}
            style={{
              x: trackX,
              display: 'flex',
              gap: '24px',
              alignItems: 'stretch',
              willChange: 'transform'
            }}
          >
            {PIPELINE_STEPS.map((item, idx) => (
              <PipelineCard
                key={item.step}
                item={item}
                index={idx}
                total={PIPELINE_STEPS.length}
                smoothProgress={smoothProgress}
              />
            ))}
          </motion.div>
        </div>

        {/* Bottom Personas / Input-Output Strip */}
        <div style={{
          maxWidth: '1360px',
          width: '100%',
          margin: '0 auto',
          paddingRight: '68px',
          boxSizing: 'border-box',
          display: 'grid',
          gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
          gap: '12px',
          borderTop: '1px solid rgba(232, 210, 181, 0.14)',
          paddingTop: '14px'
        }}>
          {USER_PERSONAS.map((persona) => {
            const Icon = persona.icon;
            return (
              <div
                key={persona.role}
                style={{
                  backgroundColor: 'rgba(89, 9, 7, 0.35)',
                  border: '1px solid rgba(232, 210, 181, 0.18)',
                  borderRadius: '4px',
                  padding: '10px 14px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '4px'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '6px', color: 'var(--cream-beige)', fontWeight: 800, fontSize: '0.78rem' }}>
                  <Icon size={13} />
                  <span>{persona.role}</span>
                </div>
                <div style={{ fontSize: '0.70rem', color: 'rgba(232, 210, 181, 0.75)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  <strong style={{ color: '#FFF6EB' }}>In:</strong> {persona.input} &nbsp;·&nbsp; <strong style={{ color: '#4ADE80' }}>Out:</strong> {persona.output}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
