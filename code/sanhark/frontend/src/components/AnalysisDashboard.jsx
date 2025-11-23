import React, { useState } from 'react';
import { AlertCircle, CheckCircle, AlertTriangle, Info, X } from 'lucide-react';
import './AnalysisDashboard.css';
import GraphVisualizationModal from './Graphvisualizationmodal';

export default function AnalysisDashboard({ analysisData, onClose }) {
  const [showAllBom, setShowAllBom] = useState(false);
  const [showGraphModal, setShowGraphModal] = useState(false);

  if (!analysisData || !analysisData.success) {
    return null;
  }

  const { summary, validation, bom, parsed_data } = analysisData;
  const status = summary?.status || 'unknown';

  const getStatusIcon = () => {
    switch (status) {
      case 'good':
        return <CheckCircle className="status-icon good" size={48} />;
      case 'caution':
      case 'warning':
        return <AlertTriangle className="status-icon warning" size={48} />;
      case 'error':
        return <AlertCircle className="status-icon error" size={48} />;
      default:
        return <Info className="status-icon" size={48} />;
    }
  };

  const getStatusText = () => {
    switch (status) {
      case 'good':
        return '✅ 회로가 정상입니다';
      case 'caution':
        return '⚠️ 일부 주의사항이 있습니다';
      case 'warning':
        return '⚠️ 경고가 발견되었습니다';
      case 'error':
        return '🚨 오류가 발견되었습니다';
      default:
        return '분석 완료';
    }
  };

  const errors = validation?.errors || [];
  const warnings = validation?.warnings || [];
  const info = validation?.info || [];
  const stats = parsed_data?.statistics || {};

  return (
    <>
      <div className="dashboard-overlay" onClick={onClose}>
        <div className="dashboard-container" onClick={(e) => e.stopPropagation()}>
          <div className="dashboard-header">
            <h2>회로 분석 결과</h2>
            <button className="close-btn" onClick={onClose}>
              <X size={24} />
            </button>
          </div>

          <div className="dashboard-content">
            {/* 전체 상태 */}
            <div className="status-card">
              {getStatusIcon()}
              <div className="status-info">
                <h3>{getStatusText()}</h3>
                <div className="status-summary">
                  <span className="stat-item">
                    <strong>{summary?.total_components || 0}</strong> 부품
                  </span>
                  <span className="stat-item error">
                    <strong>{summary?.error_count || 0}</strong> 오류
                  </span>
                  <span className="stat-item warning">
                    <strong>{summary?.warning_count || 0}</strong> 경고
                  </span>
                </div>
              </div>
            </div>

            {/* 통계 */}
            {stats.component_types && (
              <div className="stats-card">
                <h4>📊 부품 구성</h4>
                <div className="component-list">
                  {Object.entries(stats.component_types).map(([type, count]) => (
                    <div key={type} className="component-item">
                      <span className="component-type">{type}</span>
                      <span className="component-count">{count}개</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 오류 */}
            {errors.length > 0 && (
              <div className="issues-card error-card">
                <h4>
                  <AlertCircle size={20} />
                  오류 ({errors.length}개)
                </h4>
                <div className="issues-list">
                  {errors.map((error, idx) => (
                    <div key={idx} className="issue-item">
                      <div className="issue-header">
                        <span className="issue-location">{error.location}</span>
                        <span className="issue-title">{error.title}</span>
                      </div>
                      <p className="issue-message">{error.message}</p>
                      <p className="issue-suggestion">💡 {error.suggestion}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 경고 */}
            {warnings.length > 0 && (
              <div className="issues-card warning-card">
                <h4>
                  <AlertTriangle size={20} />
                  경고 ({warnings.length}개)
                </h4>
                <div className="issues-list">
                  {warnings.map((warning, idx) => (
                    <div key={idx} className="issue-item">
                      <div className="issue-header">
                        <span className="issue-location">{warning.location}</span>
                        <span className="issue-title">{warning.title}</span>
                      </div>
                      <p className="issue-message">{warning.message}</p>
                      <p className="issue-suggestion">💡 {warning.suggestion}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* 정보 */}
            {info.length > 0 && (
              <div className="issues-card info-card">
                <h4>
                  <Info size={20} />
                  권장사항 ({info.length}개)
                </h4>
                <div className="issues-list">
                  {info.map((item, idx) => (
                    <div key={idx} className="issue-item">
                      <div className="issue-header">
                        <span className="issue-title">{item.title}</span>
                      </div>
                      <p className="issue-message">{item.message}</p>
                      <p className="issue-suggestion">💡 {item.suggestion}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* BOM */}
            {bom && bom.items && bom.items.length > 0 && (
              <div className="bom-card">
                <h4>📋 BOM (Bill of Materials)</h4>
                <div className="bom-summary">
                  <span>고유 부품: {bom.total_unique}개</span>
                  <span>총 수량: {bom.total_quantity}개</span>
                </div>
                
                <div style={{
                    maxHeight: '550px',
                    overflowY: 'auto'
                }}>
                  <table className="bom-table">
                    <thead>
                      <tr>
                        <th>Designator</th>
                        <th>Type</th>
                        <th>Value</th>
                        <th>Package</th>
                        <th>Qty</th>
                      </tr>
                    </thead>
                    <tbody>
                      {bom.items.map((item, idx) => (
                        <tr key={idx}>
                          <td>{item.designators}</td>
                          <td>{item.type}</td>
                          <td>{item.value}</td>
                          <td>{item.package}</td>
                          <td>{item.quantity}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* 품질 점수 카드 */}
            {analysisData.quality_score && analysisData.quality_score.success && (
              <div className="quality-score-card">
                <h4>📊 설계 품질 평가</h4>
                
                <div className="quality-score-main">
                  <div className="score-circle">
                    <div className="score-number">{analysisData.quality_score.total_score}</div>
                    <div className="score-grade">등급 {analysisData.quality_score.grade}</div>
                  </div>
                  <div className="score-description">
                    <p>{analysisData.quality_score.summary?.grade_description}</p>
                    <div className="score-highlights">
                      <span>강점: {analysisData.quality_score.summary?.strongest_category?.name} ({analysisData.quality_score.summary?.strongest_category?.score}점)</span>
                      <span>약점: {analysisData.quality_score.summary?.weakest_category?.name} ({analysisData.quality_score.summary?.weakest_category?.score}점)</span>
                    </div>
                  </div>
                </div>
                
                <div className="score-breakdown">
                  <h5>카테고리별 점수</h5>
                  {Object.entries(analysisData.quality_score.categories).map(([key, data]) => {
                    const categoryNames = {
                      'electrical_integrity': '전기적 무결성',
                      'component_selection': '부품 선택',
                      'design_complexity': '설계 복잡도',
                      'manufacturability': '제조 용이성',
                      'maintainability': '유지보수성'
                    };
                    
                    return (
                      <div key={key} className="score-category">
                        <div className="score-header">
                          <span className="score-label">{categoryNames[key]}</span>
                          <span className="score-value">{data.score}점</span>
                        </div>
                        <div className="score-bar-container">
                          <div 
                            className={`score-bar ${data.status}`}
                            style={{width: `${data.score}%`}}
                          />
                        </div>
                        {data.issues && data.issues.length > 0 && (
                          <ul className="score-issues">
                            {data.issues.map((issue, idx) => (
                              <li key={idx}>{issue}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    );
                  })}
                </div>
                
                {analysisData.quality_score.recommendations && analysisData.quality_score.recommendations.length > 0 && (
                  <div className="score-recommendations">
                    <h5>💡 개선 권장사항</h5>
                    <ul>
                      {analysisData.quality_score.recommendations.map((rec, idx) => (
                        <li key={idx}>{rec}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>  /* ← 여기서 품질 점수 카드 끝 */
            )}

            {/* 🆕 그래프 시각화 버튼 - 품질 점수 카드 밖에 배치 */}
            {analysisData.graph_analysis && analysisData.graph_analysis.success && (
              <button 
                className="graph-visualization-btn"
                onClick={() => setShowGraphModal(true)}
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                  <circle cx="12" cy="12" r="3"/>
                  <circle cx="5" cy="5" r="2"/>
                  <circle cx="19" cy="5" r="2"/>
                  <circle cx="5" cy="19" r="2"/>
                  <circle cx="19" cy="19" r="2"/>
                  <line x1="7" y1="5" x2="10" y2="10"/>
                  <line x1="17" y1="5" x2="14" y2="10"/>
                  <line x1="7" y1="19" x2="10" y2="14"/>
                  <line x1="17" y1="19" x2="14" y2="14"/>
                </svg>
                <span>그래프 시각화</span>
              </button>
            )}

            {/* KiCad ERC 검증 표시 */}
            <p style={{
              textAlign: 'center',
              fontSize: '14px',
              color: '#52525b',
              marginTop: '24px',
              paddingTop: '16px',
              borderTop: '1px solid #27272a'
            }}>
              * 본 리포트는 KiCad ERC Check를 거쳐 검증된 리포트입니다
            </p>
          </div>
        </div>
      </div>

      {/* 그래프 시각화 모달 */}
      {showGraphModal && analysisData.graph_analysis && (
        <GraphVisualizationModal 
          graphData={analysisData.graph_analysis}
          onClose={() => setShowGraphModal(false)}
        />
      )}
    </>
  );
}