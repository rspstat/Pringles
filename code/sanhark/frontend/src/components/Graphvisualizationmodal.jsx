import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import './GraphVisualizationModal.css';

export default function GraphVisualizationModal({ graphData, onClose }) {
  const canvasRef = useRef(null);
  const [selectedView, setSelectedView] = useState('network'); // network, connectivity, centrality

  useEffect(() => {
    if (canvasRef.current) {
      drawGraph();
    }
  }, [graphData, selectedView]);

  const drawGraph = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const width = canvas.width;
    const height = canvas.height;

    // 캔버스 초기화
    ctx.fillStyle = '#18181b';
    ctx.fillRect(0, 0, width, height);

    if (selectedView === 'network') {
      drawNetworkGraph(ctx, width, height);
    } else if (selectedView === 'connectivity') {
      drawConnectivityGraph(ctx, width, height);
    } else if (selectedView === 'centrality') {
      drawCentralityGraph(ctx, width, height);
    }
  };

  const drawNetworkGraph = (ctx, width, height) => {
    const { connectivity } = graphData;
    if (!connectivity || !connectivity.components) return;

    const components = connectivity.components;
    const totalNodes = components.reduce((sum, comp) => sum + comp.length, 0);

    // 각 컴포넌트를 원형으로 배치
    const centerX = width / 2;
    const centerY = height / 2;
    const maxRadius = Math.min(width, height) / 2.5;

    let nodeIndex = 0;
    const nodePositions = {};

    components.forEach((component, compIndex) => {
      const compRadius = maxRadius * (0.6 + 0.4 * (component.length / totalNodes));
      const angleOffset = (compIndex / components.length) * Math.PI * 2;

      component.forEach((node, i) => {
        const angle = angleOffset + (i / component.length) * Math.PI * 2;
        const x = centerX + Math.cos(angle) * compRadius;
        const y = centerY + Math.sin(angle) * compRadius;
        nodePositions[node] = { x, y };
        nodeIndex++;
      });
    });

    // 엣지 그리기
    ctx.strokeStyle = '#3f3f46';
    ctx.lineWidth = 1;
    components.forEach(component => {
      for (let i = 0; i < component.length; i++) {
        for (let j = i + 1; j < component.length; j++) {
          const pos1 = nodePositions[component[i]];
          const pos2 = nodePositions[component[j]];
          
          ctx.beginPath();
          ctx.moveTo(pos1.x, pos1.y);
          ctx.lineTo(pos2.x, pos2.y);
          ctx.stroke();
        }
      }
    });

    // 노드 그리기
    Object.entries(nodePositions).forEach(([node, pos]) => {
      const isIsolated = connectivity.isolated_parts.includes(node);
      
      ctx.beginPath();
      ctx.arc(pos.x, pos.y, isIsolated ? 5 : 8, 0, Math.PI * 2);
      ctx.fillStyle = isIsolated ? '#ef4444' : '#3b82f6';
      ctx.fill();

      // 라벨
      ctx.fillStyle = '#d4d4d8';
      ctx.font = '10px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(node, pos.x, pos.y - 12);
    });
  };

  const drawConnectivityGraph = (ctx, width, height) => {
    const { connectivity } = graphData;
    if (!connectivity) return;

    const components = connectivity.components;
    const barWidth = 60;
    const spacing = 20;
    const startX = (width - (components.length * (barWidth + spacing))) / 2;
    const maxHeight = height * 0.6;
    const maxSize = Math.max(...components.map(c => c.length));

    ctx.fillStyle = '#d4d4d8';
    ctx.font = '14px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('연결 컴포넌트 분포', width / 2, 30);

    components.forEach((component, index) => {
      const barHeight = (component.length / maxSize) * maxHeight;
      const x = startX + index * (barWidth + spacing);
      const y = height - 100 - barHeight;

      // 막대 그리기
      const gradient = ctx.createLinearGradient(x, y, x, y + barHeight);
      gradient.addColorStop(0, '#3b82f6');
      gradient.addColorStop(1, '#1e40af');
      ctx.fillStyle = gradient;
      ctx.fillRect(x, y, barWidth, barHeight);

      // 테두리
      ctx.strokeStyle = '#60a5fa';
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, barWidth, barHeight);

      // 개수 표시
      ctx.fillStyle = '#f4f4f5';
      ctx.font = 'bold 16px sans-serif';
      ctx.fillText(component.length, x + barWidth / 2, y - 10);

      // 라벨
      ctx.fillStyle = '#a1a1aa';
      ctx.font = '12px sans-serif';
      ctx.fillText(`그룹 ${index + 1}`, x + barWidth / 2, height - 70);
    });

    // 범례
    ctx.fillStyle = '#d4d4d8';
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`총 ${components.length}개 그룹, ${connectivity.isolated_parts.length}개 고립`, 20, height - 20);
  };

  const drawCentralityGraph = (ctx, width, height) => {
    const { centrality } = graphData;
    if (!centrality || !centrality.most_central) return;

    const centerX = width / 2;
    const centerY = height / 2 + 5;
    const maxRadius = Math.min(width, height) / 2.5;

    ctx.fillStyle = '#d4d4d8';
    ctx.font = '14px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('부품 중심성 (상위 5개)', width / 2, 12);

    centrality.most_central.forEach(([part, score], index) => {
      const angle = (index / centrality.most_central.length) * Math.PI * 2 - Math.PI / 2;
      const radius = score * maxRadius;
      const x = centerX + Math.cos(angle) * radius;
      const y = centerY + Math.sin(angle) * radius;

      // 중심에서 노드까지 선
      ctx.strokeStyle = '#3f3f46';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(centerX, centerY);
      ctx.lineTo(x, y);
      ctx.stroke();

      // 노드
      const nodeRadius = 15 + score * 20;
      const gradient = ctx.createRadialGradient(x, y, 0, x, y, nodeRadius);
      gradient.addColorStop(0, '#8b5cf6');
      gradient.addColorStop(1, '#6366f1');
      ctx.fillStyle = gradient;
      ctx.beginPath();
      ctx.arc(x, y, nodeRadius, 0, Math.PI * 2);
      ctx.fill();

      // 테두리
      ctx.strokeStyle = '#a78bfa';
      ctx.lineWidth = 2;
      ctx.stroke();

      // 라벨
      ctx.fillStyle = '#f4f4f5';
      ctx.font = 'bold 12px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(part, x, y + 3);

      // 점수
      ctx.font = '10px sans-serif';
      ctx.fillText((score * 100).toFixed(0) + '%', x, y + nodeRadius + 15);
    });

    // 중심점
    ctx.fillStyle = '#71717a';
    ctx.beginPath();
    ctx.arc(centerX, centerY, 5, 0, Math.PI * 2);
    ctx.fill();

    // Hub 부품 표시
    if (centrality.hub_parts && centrality.hub_parts.length > 0) {
      ctx.fillStyle = '#fbbf24';
      ctx.font = '12px sans-serif';
      ctx.textAlign = 'left';
      ctx.fillText(`Hub 부품: ${centrality.hub_parts.join(', ')}`, 20, height - 20);
    }
  };

  return (
    <div className="graph-modal-overlay" onClick={onClose}>
      <div className="graph-modal-container" onClick={(e) => e.stopPropagation()}>
        <div className="graph-modal-header">
          <h2>회로 그래프 시각화</h2>
          <button className="close-btn" onClick={onClose}>
            <X size={24} />
          </button>
        </div>

        <div className="graph-view-tabs">
          <button
            className={`tab-btn ${selectedView === 'network' ? 'active' : ''}`}
            onClick={() => setSelectedView('network')}
          >
            네트워크 그래프
          </button>
          <button
            className={`tab-btn ${selectedView === 'connectivity' ? 'active' : ''}`}
            onClick={() => setSelectedView('connectivity')}
          >
            연결성 분석
          </button>
          <button
            className={`tab-btn ${selectedView === 'centrality' ? 'active' : ''}`}
            onClick={() => setSelectedView('centrality')}
          >
            중심성 분석
          </button>
        </div>

        <div className="graph-canvas-container">
          <canvas
            ref={canvasRef}
            width={800}
            height={600}
            className="graph-canvas"
          />
        </div>

        <div className="graph-stats">
          <div className="stat-item">
            <span className="stat-label">노드 수</span>
            <span className="stat-value">{graphData.graph_stats?.node_count || 0}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">엣지 수</span>
            <span className="stat-value">{graphData.graph_stats?.edge_count || 0}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">네트 수</span>
            <span className="stat-value">{graphData.graph_stats?.net_count || 0}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">네트워크 밀도</span>
            <span className="stat-value">
              {(graphData.network_metrics?.density * 100 || 0).toFixed(1)}%
            </span>
          </div>
          <div className="stat-item">
            <span className="stat-label">평균 차수</span>
            <span className="stat-value">{graphData.network_metrics?.average_degree || 0}</span>
          </div>
          <div className="stat-item">
            <span className="stat-label">네트워크 지름</span>
            <span className="stat-value">{graphData.network_metrics?.diameter || 0}</span>
          </div>
        </div>
      </div>
    </div>
  );
}