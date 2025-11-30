import React, { useState } from 'react';
import { AlertCircle, CheckCircle, AlertTriangle, Info, X, ChevronDown, ChevronRight, Zap, TrendingUp } from 'lucide-react';
import { Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer } from 'recharts';
import './AnalysisDashboard.css';

// 품질 점수 카드 컴포넌트
function QualityScoreCard({ qualityScore }) {
  const [expandedCategory, setExpandedCategory] = useState(null);

  if (!qualityScore || !qualityScore.success) {
    return null;
  }

  const { total_score, grade, categories, recommendations, summary } = qualityScore;

  // 레이더 차트 데이터
  const radarData = [
    {
      category: '전기적\n무결성',
      score: categories.electrical_integrity.score,
      fullMark: 100
    },
    {
      category: '부품\n선택',
      score: categories.component_selection.score,
      fullMark: 100
    },
    {
      category: '설계\n복잡도',
      score: categories.design_complexity.score,
      fullMark: 100
    },
    {
      category: '제조\n용이성',
      score: categories.manufacturability.score,
      fullMark: 100
    },
    {
      category: '유지\n보수성',
      score: categories.maintainability.score,
      fullMark: 100
    }
  ];

  // 등급별 색상
  const getGradeColor = (grade) => {
    const colors = {
      'S': 'linear-gradient(135deg, #10b981 0%, #22c55e 100%)',
      'A': 'linear-gradient(135deg, #3b82f6 0%, #60a5fa 100%)',
      'B': 'linear-gradient(135deg, #8b5cf6 0%, #a78bfa 100%)',
      'C': 'linear-gradient(135deg, #f59e0b 0%, #fbbf24 100%)',
      'D': 'linear-gradient(135deg, #ef4444 0%, #f87171 100%)'
    };
    return colors[grade] || colors['D'];
  };

  // 우선순위 뱃지 색상
  const getPriorityBadge = (priority) => {
    const styles = {
      high: { bg: '#fee2e2', color: '#991b1b', label: '높음' },
      medium: { bg: '#fef3c7', color: '#92400e', label: '중간' },
      low: { bg: '#dbeafe', color: '#1e40af', label: '낮음' }
    };
    return styles[priority] || styles.low;
  };

  const categoryNames = {
    "electrical_integrity": "전기적 무결성",
    "component_selection": "부품 선택",
    "design_complexity": "설계 복잡도",
    "manufacturability": "제조 용이성",
    "maintainability": "유지보수성"
  };

  return (
    <div className="quality-score-card">
      <h4>📊 설계 품질 평가</h4>
      
      {/* 메인 점수 + 레이더 차트 */}
      <div className="quality-main-section">
        {/* 점수 원 */}
        <div className="score-circle-container">
          <div 
            className="score-circle" 
            style={{ background: getGradeColor(grade) }}
          >
            <div className="score-number">{total_score}</div>
            <div className="score-grade">등급 {grade}</div>
          </div>
          <div className="score-description-mini">
            <p>{summary.grade_description}</p>
          </div>
        </div>

        {/* 레이더 차트 */}
        <div className="radar-chart-container">
          <ResponsiveContainer width="100%" height={280}>
            <RadarChart data={radarData}>
              <PolarGrid stroke="#3f3f46" />
              <PolarAngleAxis 
                dataKey="category" 
                tick={{ fill: '#a1a1aa', fontSize: 12 }}
              />
              <PolarRadiusAxis 
                angle={90} 
                domain={[0, 100]} 
                tick={{ fill: '#71717a', fontSize: 10 }}
              />
              <Radar 
                name="점수" 
                dataKey="score" 
                stroke="#3b82f6" 
                fill="#3b82f6" 
                fillOpacity={0.6} 
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 강점/약점 */}
      <div className="strength-weakness">
        <div className="strength-item">
          <span className="label">💪 강점</span>
          <span className="value">
            {summary.strongest_category.name} ({summary.strongest_category.score}점)
          </span>
        </div>
        <div className="weakness-item">
          <span className="label">⚠️ 약점</span>
          <span className="value">
            {summary.weakest_category.name} ({summary.weakest_category.score}점)
          </span>
        </div>
      </div>

      {/* 액션 아이템 */}
      {recommendations && recommendations.length > 0 && (
        <div className="action-items-section">
          <h5>
            <Zap size={18} />
            추천 개선사항 ({recommendations.length}개)
          </h5>
          <div className="action-items-list">
            {recommendations.map((item, idx) => {
              const badge = getPriorityBadge(item.priority);
              return (
                <div key={idx} className="action-item">
                  <div className="action-header">
                    <div className="action-left">
                      <span 
                        className="priority-badge"
                        style={{ 
                          background: badge.bg, 
                          color: badge.color 
                        }}
                      >
                        {idx + 1}순위 · {badge.label}
                      </span>
                      {item.quick_fix && (
                        <span className="quick-fix-badge">
                          <Zap size={12} />
                          빠른 수정 가능
                        </span>
                      )}
                    </div>
                    <div className="expected-improvement">
                      <TrendingUp size={14} />
                      +{item.expected_improvement}점
                    </div>
                  </div>
                  <div className="action-content">
                    <div className="action-category">{item.category}</div>
                    <div className="action-issue">{item.issue}</div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* 카테고리별 상세 점수 */}
      <div className="categories-detail">
        <h5>카테고리별 상세 점수</h5>
        {Object.entries(categories).map(([key, data]) => {
          const isExpanded = expandedCategory === key;
          return (
            <div key={key} className="category-detail-item">
              <div 
                className="category-detail-header"
                onClick={() => setExpandedCategory(isExpanded ? null : key)}
              >
                <div className="category-detail-left">
                  {isExpanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                  <span className="category-name">{categoryNames[key]}</span>
                </div>
                <div className="category-detail-right">
                  <span className="category-score">{data.score}점</span>
                  <div className="category-bar-mini">
                    <div 
                      className={`category-bar-fill ${data.status}`}
                      style={{ width: `${data.score}%` }}
                    />
                  </div>
                </div>
              </div>
              
              {isExpanded && data.issues && data.issues.length > 0 && (
                <div className="category-detail-content">
                  <ul className="category-issues">
                    {data.issues.map((issue, idx) => (
                      <li key={idx}>{issue}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default QualityScoreCard;