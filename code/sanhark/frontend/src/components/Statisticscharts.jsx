import React from 'react';
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from 'recharts';

// 부품 구성 파이 차트
export function ComponentDistributionChart({ stats }) {
  if (!stats || !stats.component_types) {
    return null;
  }

  const componentTypes = stats.component_types;
  
  // 데이터 변환
  const chartData = Object.entries(componentTypes)
    .map(([type, count]) => ({
      name: type.charAt(0).toUpperCase() + type.slice(1),
      value: count,
      displayName: getKoreanName(type)
    }))
    .filter(item => item.value > 0)
    .sort((a, b) => b.value - a.value);

  // 색상 팔레트 (더 세련된 색상)
  const COLORS = [
    '#3b82f6', // 파랑
    '#10b981', // 초록
    '#f59e0b', // 주황
    '#8b5cf6', // 보라
    '#ef4444', // 빨강
    '#06b6d4', // 청록
    '#ec4899', // 분홍
    '#84cc16', // 연두
    '#f97316', // 주황
    '#6366f1'  // 남색
  ];

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      return (
        <div style={{
          background: '#27272a',
          border: '1px solid #3f3f46',
          padding: '8px 12px',
          borderRadius: '6px'
        }}>
          <p style={{ color: '#f4f4f5', margin: 0, fontSize: '13px' }}>
            {payload[0].payload.displayName}
          </p>
          <p style={{ color: '#a1a1aa', margin: '4px 0 0 0', fontSize: '12px' }}>
            {payload[0].value}개 ({((payload[0].value / stats.total_parts) * 100).toFixed(1)}%)
          </p>
        </div>
      );
    }
    return null;
  };

  // 라벨 렌더링 함수
  const renderLabel = (entry) => {
    const percent = ((entry.value / stats.total_parts) * 100).toFixed(0);
    if (percent < 5) return ''; // 5% 미만은 라벨 생략
    return `${entry.displayName} ${percent}%`;
  };

  return (
    <div className="chart-card">
      <h4>📊 부품 구성 비율</h4>
      <ResponsiveContainer width="100%" height={320}>
        <PieChart>
          <Pie
            data={chartData}
            cx="50%"
            cy="50%"
            labelLine={false}
            label={renderLabel}
            outerRadius={90}
            fill="#8884d8"
            dataKey="value"
            stroke="none"
          >
            {chartData.map((entry, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="chart-legend">
        {chartData.map((item, index) => (
          <div key={index} className="legend-item">
            <span 
              className="legend-color" 
              style={{ background: COLORS[index % COLORS.length] }}
            />
            <span className="legend-label">{item.displayName}</span>
            <span className="legend-value">{item.value}개</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// 오류 분포 도넛 차트
export function ErrorDistributionChart({ validation }) {
  if (!validation || !validation.summary) {
    return null;
  }

  const summary = validation.summary;
  
  const chartData = [
    { 
      name: '치명적', 
      value: summary.critical_count || summary.total_critical || 0,
      color: '#dc2626',
      displayName: '치명적 오류'
    },
    { 
      name: '오류', 
      value: summary.total_errors || summary.error_count || 0,
      color: '#ef4444',
      displayName: '일반 오류'
    },
    { 
      name: '경고', 
      value: summary.total_warnings || summary.warning_count || 0,
      color: '#f59e0b',
      displayName: '경고'
    }
  ].filter(item => item.value > 0);

  const totalIssues = chartData.reduce((sum, item) => sum + item.value, 0);

  if (totalIssues === 0) {
    return (
      <div className="chart-card">
        <h4>🎯 오류 분포</h4>
        <div className="no-issues-message">
          <div className="no-issues-icon">✅</div>
          <p>오류가 없습니다!</p>
          <span>완벽한 회로입니다</span>
        </div>
      </div>
    );
  }

  const CustomTooltip = ({ active, payload }) => {
    if (active && payload && payload.length) {
      return (
        <div style={{
          background: '#27272a',
          border: '1px solid #3f3f46',
          padding: '8px 12px',
          borderRadius: '6px'
        }}>
          <p style={{ color: '#f4f4f5', margin: 0, fontSize: '13px' }}>
            {payload[0].payload.displayName}
          </p>
          <p style={{ color: '#a1a1aa', margin: '4px 0 0 0', fontSize: '12px' }}>
            {payload[0].value}개 ({((payload[0].value / totalIssues) * 100).toFixed(1)}%)
          </p>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="chart-card">
      <h4>🎯 오류 분포</h4>
      <div className="donut-chart-container">
        <ResponsiveContainer width="100%" height={320}>
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={63}
              outerRadius={100}
              fill="#8884d8"
              paddingAngle={3}
              dataKey="value"
              stroke="none"
            >
              {chartData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.color} />
              ))}
            </Pie>
            <Tooltip content={<CustomTooltip />} />
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center">
          <div className="donut-total">{totalIssues}</div>
          <div className="donut-label">전체 이슈</div>
        </div>
      </div>
      <div className="chart-stats">
        {chartData.map((item, index) => (
          <div key={index} className="stat-item" style={{ borderLeftColor: item.color }}>
            <div className="stat-label">{item.displayName}</div>
            <div className="stat-value">{item.value}개</div>
            <div className="stat-percent">
              {((item.value / totalIssues) * 100).toFixed(1)}%
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// 한글 이름 매핑
function getKoreanName(type) {
  const names = {
    'capacitor': '커패시터',
    'resistor': '저항',
    'ic': 'IC',
    'diode': '다이오드',
    'led': 'LED',
    'transistor': '트랜지스터',
    'inductor': '인덕터',
    'connector': '커넥터',
    'crystal': '크리스탈',
    'jumper': '점퍼',
    'switch': '스위치',
    'other': '기타'
  };
  return names[type.toLowerCase()] || type;
}