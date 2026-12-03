import React, { useEffect, useRef, useState } from 'react';

export default function TacticalAnalyticsCanvas({ telemetryFrames, events = [], selectedPlayerId }) {
  const canvasRef = useRef(null);
  const [scope, setScope] = useState('all'); // 'all' | 'selected' | 'alpha' | 'beta'
  const [showHeatmap, setShowHeatmap] = useState(true);
  const [showPassNet, setShowPassNet] = useState(true);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;
    const padX = 24;
    const padY = 20;
    const pitchW = w - padX * 2;
    const pitchH = h - padY * 2;

    const toX = (mX) => padX + (Math.max(0, Math.min(105, mX)) / 105) * pitchW;
    const toY = (mY) => padY + (Math.max(0, Math.min(68, mY)) / 68) * pitchH;

    ctx.clearRect(0, 0, w, h);

    // Pitch Background
    ctx.fillStyle = '#122117';
    ctx.fillRect(0, 0, w, h);

    // 1. Positional Density Heatmap
    if (showHeatmap && telemetryFrames && telemetryFrames.length > 0) {
      telemetryFrames.forEach((frame) => {
        (frame.players || []).forEach((p) => {
          if (scope === 'selected' && p.id !== selectedPlayerId) return;
          if (scope === 'alpha' && p.team !== 'alpha') return;
          if (scope === 'beta' && p.team !== 'beta') return;

          const px = toX(p.pitch_x ?? 50);
          const py = toY(p.pitch_y ?? 34);
          const grad = ctx.createRadialGradient(px, py, 1, px, py, 22);
          if (p.team === 'alpha') {
            grad.addColorStop(0, 'rgba(230, 57, 70, 0.14)');
            grad.addColorStop(1, 'rgba(230, 57, 70, 0)');
          } else {
            grad.addColorStop(0, 'rgba(72, 202, 228, 0.14)');
            grad.addColorStop(1, 'rgba(72, 202, 228, 0)');
          }
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(px, py, 22, 0, Math.PI * 2);
          ctx.fill();
        });
      });
    }

    // 2. Pitch Markings
    ctx.strokeStyle = 'rgba(232, 210, 181, 0.35)';
    ctx.lineWidth = 1.2;
    ctx.strokeRect(padX, padY, pitchW, pitchH);
    ctx.beginPath();
    ctx.moveTo(padX + pitchW / 2, padY);
    ctx.lineTo(padX + pitchW / 2, padY + pitchH);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(padX + pitchW / 2, padY + pitchH / 2, 34, 0, Math.PI * 2);
    ctx.stroke();
    ctx.strokeRect(padX, padY + pitchH * 0.22, pitchW * 0.16, pitchH * 0.56);
    ctx.strokeRect(padX + pitchW * 0.84, padY + pitchH * 0.22, pitchW * 0.16, pitchH * 0.56);

    // 3. Passing Network Arrows
    if (showPassNet && events && events.length > 0) {
      const passEvents = events.filter((e) => e.type === 'PASS' && e.from_pos && e.to_pos);
      passEvents.forEach((evt) => {
        if (scope === 'alpha' && evt.team !== 'alpha') return;
        if (scope === 'beta' && evt.team !== 'beta') return;
        if (scope === 'selected' && evt.from_player !== selectedPlayerId && evt.to_player !== selectedPlayerId) return;

        const x1 = toX(evt.from_pos[0]);
        const y1 = toY(evt.from_pos[1]);
        const x2 = toX(evt.to_pos[0]);
        const y2 = toY(evt.to_pos[1]);

        ctx.save();
        ctx.strokeStyle = evt.team === 'alpha' ? 'rgba(255, 138, 138, 0.85)' : 'rgba(142, 202, 230, 0.85)';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();

        // Arrowhead
        const angle = Math.atan2(y2 - y1, x2 - x1);
        ctx.fillStyle = '#4ADE80';
        ctx.beginPath();
        ctx.moveTo(x2, y2);
        ctx.lineTo(x2 - 8 * Math.cos(angle - Math.PI / 6), y2 - 8 * Math.sin(angle - Math.PI / 6));
        ctx.lineTo(x2 - 8 * Math.cos(angle + Math.PI / 6), y2 - 8 * Math.sin(angle + Math.PI / 6));
        ctx.closePath();
        ctx.fill();

        // Origin node
        ctx.beginPath();
        ctx.arc(x1, y1, 4, 0, Math.PI * 2);
        ctx.fillStyle = evt.team === 'alpha' ? '#E63946' : '#48CAE4';
        ctx.fill();
        ctx.restore();
      });
    }
  }, [telemetryFrames, events, selectedPlayerId, scope, showHeatmap, showPassNet]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          {[
            { id: 'all', label: 'All Players' },
            { id: 'selected', label: selectedPlayerId ? `Player #${selectedPlayerId}` : 'Selected' },
            { id: 'alpha', label: 'Team Alpha' },
            { id: 'beta', label: 'Team Beta' }
          ].map((btn) => (
            <button
              key={btn.id}
              onClick={() => setScope(btn.id)}
              style={{
                backgroundColor: scope === btn.id ? 'var(--cream-beige)' : 'rgba(255,255,255,0.06)',
                color: scope === btn.id ? 'var(--burgundy-deep)' : 'var(--cream-beige)',
                border: '1px solid rgba(232, 210, 181, 0.25)',
                borderRadius: '3px',
                padding: '4px 10px',
                fontSize: '0.70rem',
                fontWeight: 800,
                cursor: 'pointer'
              }}
            >
              {btn.label}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', gap: '6px' }}>
          <button
            onClick={() => setShowHeatmap(!showHeatmap)}
            style={{
              backgroundColor: showHeatmap ? 'rgba(230, 57, 70, 0.28)' : 'transparent',
              color: '#FFF6EB',
              border: '1px solid rgba(232, 210, 181, 0.3)',
              borderRadius: '3px',
              padding: '4px 10px',
              fontSize: '0.68rem',
              fontWeight: 700,
              cursor: 'pointer'
            }}
          >
            Heatmap: {showHeatmap ? 'ON' : 'OFF'}
          </button>
          <button
            onClick={() => setShowPassNet(!showPassNet)}
            style={{
              backgroundColor: showPassNet ? 'rgba(74, 222, 128, 0.22)' : 'transparent',
              color: '#FFF6EB',
              border: '1px solid rgba(232, 210, 181, 0.3)',
              borderRadius: '3px',
              padding: '4px 10px',
              fontSize: '0.68rem',
              fontWeight: 700,
              cursor: 'pointer'
            }}
          >
            Pass Network: {showPassNet ? 'ON' : 'OFF'}
          </button>
        </div>
      </div>

      <canvas
        ref={canvasRef}
        width={680}
        height={360}
        style={{
          width: '100%',
          maxWidth: '720px',
          aspectRatio: '680/360',
          borderRadius: '4px',
          border: '1px solid rgba(232, 210, 181, 0.25)',
          display: 'block'
        }}
      />
    </div>
  );
}
