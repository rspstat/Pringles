import React, { useEffect, useRef, useState } from 'react';
import { X } from 'lucide-react';
import './GraphVisualizationModal.css';

// 🆕 선분 병합 함수 (토막난 와이어들을 하나의 경로로 묶기)
const mergeWireSegments = (wires) => {
  if (!wires || wires.length === 0) return [];

  // 각 와이어의 시작점과 끝점 추출
  const segments = wires.map(wire => {
    const points = wire.points || [];
    if (points.length < 2) return null;
    
    return {
      start: points[0],
      end: points[points.length - 1],
      points: points,
      originalWire: wire
    };
  }).filter(s => s !== null);

  if (segments.length === 0) return [];

  const mergedPaths = [];
  const used = new Set();

  // DFS로 연결된 선분들을 찾아 병합
  for (let i = 0; i < segments.length; i++) {
    if (used.has(i)) continue;

    const currentPath = [];
    const visited = new Set();
    
    // 현재 세그먼트부터 시작하는 경로 구축
    const buildPath = (segIndex, reverse = false) => {
      if (visited.has(segIndex)) return;
      visited.add(segIndex);
      used.add(segIndex);

      const seg = segments[segIndex];
      if (reverse) {
        currentPath.push(...seg.points.reverse());
      } else {
        if (currentPath.length === 0) {
          currentPath.push(...seg.points);
        } else {
          // 첫 포인트 중복 제거
          currentPath.push(...seg.points.slice(1));
        }
      }

      // 현재 끝점에 연결된 다음 세그먼트 찾기
      const lastPoint = currentPath[currentPath.length - 1];
      
      for (let j = 0; j < segments.length; j++) {
        if (visited.has(j)) continue;

        const nextSeg = segments[j];
        const dist1 = Math.hypot(
          nextSeg.start.x - lastPoint.x,
          nextSeg.start.y - lastPoint.y
        );
        const dist2 = Math.hypot(
          nextSeg.end.x - lastPoint.x,
          nextSeg.end.y - lastPoint.y
        );

        // 충분히 가깝고 연결된 것 같으면
        if (dist1 < 2) {
          buildPath(j, false);
        } else if (dist2 < 2) {
          buildPath(j, true);
        }
      }
    };

    buildPath(i);
    
    if (currentPath.length > 0) {
      mergedPaths.push({
        points: currentPath,
        originalWire: segments[i].originalWire
      });
    }
  }

  return mergedPaths;
};

// 🆕 겹친 부품 감지 함수
const detectOverlappingComponents = (components) => {
  if (!components || components.length === 0) return {};

  const overlappingGroups = {};
  const MIN_DISTANCE = 50;

  for (let i = 0; i < components.length; i++) {
    for (let j = i + 1; j < components.length; j++) {
      const comp1 = components[i];
      const comp2 = components[j];

      const dx = comp2.x - comp1.x;
      const dy = comp2.y - comp1.y;
      const distance = Math.hypot(dx, dy);

      if (distance < MIN_DISTANCE) {
        if (!overlappingGroups[comp1.name]) overlappingGroups[comp1.name] = [];
        if (!overlappingGroups[comp2.name]) overlappingGroups[comp2.name] = [];
        
        overlappingGroups[comp1.name].push(comp2.name);
        overlappingGroups[comp2.name].push(comp1.name);
      }
    }
  }

  return overlappingGroups;
};

export default function GraphVisualizationModal({ graphData, onClose }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);
  const [selectedView, setSelectedView] = useState('schematic');
  const [canvasSize, setCanvasSize] = useState({ width: 800, height: 600 });
  const [selectedComponent, setSelectedComponent] = useState(null);
  const [componentPositions, setComponentPositions] = useState([]);
  const [hoveredComponent, setHoveredComponent] = useState(null); // 🆕 마우스 호버 상태

  // 🆕 캔버스 크기를 컨테이너 크기에 맞게 설정
  const resizeCanvas = () => {
    if (containerRef.current && canvasRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      const width = rect.width - 20;
      const height = Math.max(400, rect.height - 20);
      
      setCanvasSize({ width: Math.max(600, width), height: Math.max(400, height) });
    }
  };

  useEffect(() => {
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    return () => window.removeEventListener('resize', resizeCanvas);
  }, []);

  useEffect(() => {
    if (canvasRef.current) {
      drawGraph();
    }
  }, [graphData, selectedView, canvasSize]);

  // 🆕 캔버스 클릭 처리
  const handleCanvasClick = (e) => {
    if (!canvasRef.current || componentPositions.length === 0) return;
    
    const rect = canvasRef.current.getBoundingClientRect();
    // CSS 크기 기준으로 클릭 좌표 계산 (DPR 무시)
    const clickX = (e.clientX - rect.left) * (canvasRef.current.width / rect.width);
    const clickY = (e.clientY - rect.top) * (canvasRef.current.height / rect.height);
    
    // 클릭한 위치 근처의 부품 찾기 (큰 반경으로 더 쉽게)
    let closest = null;
    let minDistance = 20; // 클릭 반경 20px
    
    for (const pos of componentPositions) {
      const distance = Math.sqrt((pos.canvasX - clickX) ** 2 + (pos.canvasY - clickY) ** 2);
      if (distance < minDistance) {
        minDistance = distance;
        closest = pos.component;
      }
    }
    
    if (closest) {
      setSelectedComponent(closest);
    } else {
      setSelectedComponent(null);
    }
  };

  // 🆕 마우스 무브 처리 (호버 감지)
  const handleCanvasMouseMove = (e) => {
    if (!canvasRef.current || componentPositions.length === 0) {
      setHoveredComponent(null);
      return;
    }
    
    const rect = canvasRef.current.getBoundingClientRect();
    const moveX = (e.clientX - rect.left) * (canvasRef.current.width / rect.width);
    const moveY = (e.clientY - rect.top) * (canvasRef.current.height / rect.height);
    
    // 호버 중인 부품 찾기
    let hovering = null;
    for (const pos of componentPositions) {
      const distance = Math.sqrt((pos.canvasX - moveX) ** 2 + (pos.canvasY - moveY) ** 2);
      if (distance < 20) {
        hovering = pos.component;
        break;
      }
    }
    
    setHoveredComponent(hovering);
  };

  // 🆕 마우스 떠날 때 호버 상태 초기화
  const handleCanvasMouseLeave = () => {
    setHoveredComponent(null);
  };

  const drawGraph = () => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const width = canvasSize.width;
    const height = canvasSize.height;

    // 캔버스 해상도 설정 (고해상도 디스플레이 대응)
    const dpr = window.devicePixelRatio || 1;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    // 캔버스 초기화
    ctx.fillStyle = '#18181b';
    ctx.fillRect(0, 0, width, height);

    if (selectedView === 'schematic') {
      drawSchematicView(ctx, width, height);
    } else if (selectedView === 'network') {
      drawNetworkGraph(ctx, width, height);
    } else if (selectedView === 'connectivity') {
      drawConnectivityGraph(ctx, width, height);
    } else if (selectedView === 'centrality') {
      drawCentralityGraph(ctx, width, height);
    }
  };

  // 🆕 회로도 위치 기반 시각화
  const drawSchematicView = (ctx, width, height) => {
    const { components_with_positions } = graphData;
    if (!components_with_positions || components_with_positions.length === 0) {
      ctx.fillStyle = '#a1a1aa';
      ctx.font = '14px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('위치 정보가 없습니다', width / 2, height / 2);
      return;
    }

    // 좌표 범위 계산
    const positions = components_with_positions.filter(c => c.x !== 0 || c.y !== 0);
    if (positions.length === 0) {
      ctx.fillStyle = '#a1a1aa';
      ctx.font = '14px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('유효한 위치 정보가 없습니다', width / 2, height / 2);
      return;
    }

    const minX = Math.min(...positions.map(c => c.x));
    const maxX = Math.max(...positions.map(c => c.x));
    const minY = Math.min(...positions.map(c => c.y));
    const maxY = Math.max(...positions.map(c => c.y));

    const padding = 80;
    const canvasWidth = width - 2 * padding;
    const canvasHeight = height - 2 * padding;

    const rangeX = maxX - minX || 100;
    const rangeY = maxY - minY || 100;

    const scaleX = canvasWidth / rangeX;
    const scaleY = canvasHeight / rangeY;
    const scale = Math.min(scaleX, scaleY);

    const offsetX = padding + (canvasWidth - (rangeX * scale)) / 2;
    const offsetY = padding + (canvasHeight - (rangeY * scale)) / 2;

    // 좌표 변환 함수
    const toCanvasX = (x) => offsetX + (x - minX) * scale;
    const toCanvasY = (y) => offsetY + (y - minY) * scale;

    // 배경 그리드
    ctx.strokeStyle = '#27272a';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 10; i++) {
      const x = offsetX + (canvasWidth / 10) * i;
      const y = offsetY + (canvasHeight / 10) * i;
      ctx.beginPath();
      ctx.moveTo(x, offsetY);
      ctx.lineTo(x, offsetY + canvasHeight);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(offsetX, y);
      ctx.lineTo(offsetX + canvasWidth, y);
      ctx.stroke();
    }

    // 🆕 와이어(연결선) 먼저 그리기 (부품 뒤로)
    const rawWires = graphData.wires || [];
    const mergedWires = mergeWireSegments(rawWires); // 🆕 선분 병합
    const wirePoints = []; // 와이어 교점 저장
    
    if (mergedWires.length > 0) {
      ctx.strokeStyle = '#78716c';
      ctx.lineWidth = 2;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';

      // 병합된 경로들 그리기
      for (const path of mergedWires) {
        const points = path.points || [];
        if (points.length < 2) continue;

        ctx.beginPath();
        for (let i = 0; i < points.length; i++) {
          const px = toCanvasX(points[i].x);
          const py = toCanvasY(points[i].y);

          if (i === 0) {
            ctx.moveTo(px, py);
          } else {
            ctx.lineTo(px, py);
          }
          
          // 모든 와이어 포인트 저장 (교점 표시용)
          wirePoints.push({ x: px, y: py });
        }
        ctx.stroke();
      }
    }

    // 부품 그리기
    // 🆕 겹친 부품 감지 (위치 조정 없음, 와이어는 그대로 유지)
    const overlappingGroups = detectOverlappingComponents(components_with_positions);
    
    const componentPositionsData = [];
    components_with_positions.forEach(comp => {
      const x = toCanvasX(comp.x);
      const y = toCanvasY(comp.y);
      const isHovered = hoveredComponent?.name === comp.name;
      const isSelected = selectedComponent?.name === comp.name;

      // 부품 타입별 기본 색상 (오류 여부와 무관)
      let color = '#3b82f6'; // 기본 파랑
      let borderColor = '#1e40af';

      // 타입별 색상
      if (comp.type === 'resistor') {
        color = '#10b981';
        borderColor = '#047857';
      } else if (comp.type === 'capacitor') {
        color = '#f59e0b';
        borderColor = '#d97706';
      } else if (comp.type === 'inductor') {
        color = '#8b5cf6';
        borderColor = '#7c3aed';
      } else if (comp.type === 'ic') {
        color = '#3b82f6';
        borderColor = '#1e40af';
      }

      // 부품 원형 그리기 (타입 색상 유지)
      let radius = 10;
      
      // 🆕 호버 상태에서 반경 확대
      if (isHovered || isSelected) {
        radius = 12;
      }
      
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fill();

      // 테두리 (선택/호버 상태에서 두껍고 밝게)
      if (isSelected) {
        ctx.strokeStyle = '#fbbf24'; // 노란색 - 선택됨
        ctx.lineWidth = 4;
      } else if (isHovered) {
        ctx.strokeStyle = '#60a5fa'; // 하늘색 - 호버 중
        ctx.lineWidth = 3;
      } else {
        ctx.strokeStyle = borderColor;
        ctx.lineWidth = 2;
      }
      ctx.stroke();

      // 오류 부품에 빨간 원으로 표시
      if (comp.hasError) {
        ctx.strokeStyle = '#ef4444';
        ctx.lineWidth = isSelected ? 5 : 4;
        ctx.beginPath();
        ctx.arc(x, y, radius + 6, 0, Math.PI * 2);
        ctx.stroke();
      }

      // 🆕 겹친 부품 경고 표시 (점선 원)
      if (overlappingGroups[comp.name]) {
        ctx.strokeStyle = '#fbbf24'; // 주황색 경고
        ctx.lineWidth = 2;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.arc(x, y, radius + 12, 0, Math.PI * 2);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // 부품명 표시 (텍스트 확대)
      ctx.fillStyle = '#e4e4e7';
      ctx.font = 'bold 12px sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(comp.name, x, y - radius - 14);

      // 값 표시 (있으면, 텍스트 확대)
      if (comp.value) {
        ctx.font = '10px sans-serif';
        ctx.fillStyle = '#a1a1aa';
        ctx.fillText(comp.value, x, y + radius + 16);
      }

      // 오류 요약만 표시 (간단함)
      if (comp.hasError && comp.errorSummary) {
        ctx.font = 'bold 9px sans-serif';
        ctx.fillStyle = '#fca5a5';
        ctx.textAlign = 'center';
        ctx.fillText(comp.errorSummary, x, y + radius + 28);
      }

      // 부품 위치 정보 저장 (클릭 감지용)
      componentPositionsData.push({
        canvasX: x,
        canvasY: y,
        component: comp
      });
    });

    // 컴포넌트 위치 업데이트
    setComponentPositions(componentPositionsData);

    // 범례 (텍스트 및 박스 확대)
    const legendX = 25;
    const legendY = 30;
    const legends = [
      { color: '#10b981', label: 'R (저항)' },
      { color: '#f59e0b', label: 'C (커패시터)' },
      { color: '#8b5cf6', label: 'L (인덕터)' },
      { color: '#3b82f6', label: 'IC (칩)' }
    ];

    ctx.font = 'bold 13px sans-serif';
    legends.forEach((leg, idx) => {
      const y = legendY + idx * 22;
      ctx.fillStyle = leg.color;
      ctx.fillRect(legendX, y, 16, 16);
      ctx.fillStyle = '#d4d4d8';
      ctx.textAlign = 'left';
      ctx.fillText(leg.label, legendX + 22, y + 12);
    });

    // 🆕 와이어 범례
    ctx.strokeStyle = '#64748b';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(legendX, legendY + legends.length * 22 + 6);
    ctx.lineTo(legendX + 16, legendY + legends.length * 22 + 6);
    ctx.stroke();
    ctx.fillStyle = '#d4d4d8';
    ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('와이어 (연결선)', legendX + 22, legendY + legends.length * 22 + 11);

    // 오류 범례
    ctx.fillStyle = '#ef4444';
    ctx.setLineDash([5, 5]);
    ctx.beginPath();
    ctx.arc(legendX + 8, legendY + legends.length * 22 + 28, 8, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = '#d4d4d8';
    ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText('오류', legendX + 22, legendY + legends.length * 22 + 33);

    // 통계 및 오류 요약 (텍스트 확대)
    const errorCount = components_with_positions.filter(c => c.hasError).length;
    ctx.fillStyle = '#d4d4d8';
    ctx.font = 'bold 13px sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`총 ${components_with_positions.length}개 부품`, 25, height - 50);
    
    if (errorCount > 0) {
      ctx.fillStyle = '#fca5a5';
      ctx.fillText(`${errorCount}개 부품에 오류`, 25, height - 25);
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
            className={`tab-btn ${selectedView === 'schematic' ? 'active' : ''}`}
            onClick={() => setSelectedView('schematic')}
          >
            회로도 배치
          </button>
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

        <div className="graph-canvas-container" ref={containerRef}>
          <canvas
            ref={canvasRef}
            width={canvasSize.width}
            height={canvasSize.height}
            className="graph-canvas"
            onClick={handleCanvasClick}
            onMouseMove={handleCanvasMouseMove}
            onMouseLeave={handleCanvasMouseLeave}
            style={{
              width: '100%',
              height: '100%',
              display: 'block',
              maxWidth: '100%',
              cursor: hoveredComponent ? 'pointer' : 'default'
            }}
          />
        </div>

        {/* 🆕 부품 상세 정보 팝업 */}
        {selectedComponent && (
          <div className="component-detail-popup" onClick={() => setSelectedComponent(null)}>
            <div className="component-detail-content" onClick={(e) => e.stopPropagation()}>
              <button className="close-btn" onClick={() => setSelectedComponent(null)}>
                <X size={20} />
              </button>
              
              <div className="detail-header">
                <h3>{selectedComponent.name}</h3>
                {selectedComponent.hasError && (
                  <span className="error-badge">{selectedComponent.errorSeverity?.toUpperCase()}</span>
                )}
              </div>
              
              <div className="detail-body">
                <div className="detail-row">
                  <span className="detail-label">타입:</span>
                  <span className="detail-value">{selectedComponent.type}</span>
                </div>
                
                {selectedComponent.value && (
                  <div className="detail-row">
                    <span className="detail-label">값:</span>
                    <span className="detail-value">{selectedComponent.value}</span>
                  </div>
                )}
                
                {selectedComponent.package && (
                  <div className="detail-row">
                    <span className="detail-label">패키지:</span>
                    <span className="detail-value">{selectedComponent.package}</span>
                  </div>
                )}
                
                <div className="detail-row">
                  <span className="detail-label">위치:</span>
                  <span className="detail-value">({selectedComponent.x.toFixed(1)}, {selectedComponent.y.toFixed(1)})</span>
                </div>
                
                {selectedComponent.hasError && (
                  <>
                    <div className="error-divider"></div>
                    <div className="detail-row error">
                      <span className="detail-label">오류 요약:</span>
                      <span className="detail-value error">{selectedComponent.errorSummary}</span>
                    </div>
                    <div className="detail-row error">
                      <span className="detail-label">오류 종류:</span>
                      <span className="detail-value">{selectedComponent.errorType}</span>
                    </div>
                    <div className="detail-row error">
                      <span className="detail-label">상세 내용:</span>
                      <span className="detail-value">{selectedComponent.errorMessage}</span>
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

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