import React, { useState } from 'react';
import { AlertCircle, CheckCircle, AlertTriangle, Info, X } from 'lucide-react';
import './AnalysisDashboard.css';
import GraphVisualizationModal from './Graphvisualizationmodal';
import QualityScoreCard from './QualityScoreCard';
import './QualityScoreCard.css';
import StatisticsModal from './StatisticsModal';
import './StatisticsModal.css';

export default function AnalysisDashboard({ analysisData, onClose }) {
  const [showGraphModal, setShowGraphModal] = useState(false);
  const [showStatisticsModal, setShowStatisticsModal] = useState(false);
  const handleShowStatisticsModal = () => {
    console.log('Statistics modal open - stats:', stats);
    console.log('component_types:', stats.component_types);
    setShowStatisticsModal(true);
  };

  const handleShowGraphModal = () => {
    console.log('Graph modal open - graph_analysis:', analysisData.graph_analysis);
    setShowGraphModal(true);
  };

  if (!analysisData) {
    return null;
  }

  // Normalize new analysis schema
  const summary = analysisData.summary || {};
  const stats = analysisData.statistics || summary.statistics || {};
  const status = summary.overall_status || summary.status || 'unknown';
  const bom = analysisData.bom || {};
  
  // validation이 중첩되어 있으면 펼치기
  const validation = analysisData.validation || analysisData;
  
  // Extract error arrays from nested objects
  const logicalErrors = analysisData.logical_errors || validation.logical_errors || {};
  const structuralErrors = analysisData.structural_errors || validation.structural_errors || {};
  
  // 구조적 오류 개수 계산
  const structuralErrorCount = Object.values(structuralErrors).reduce((total, issues) => {
    return total + (Array.isArray(issues) ? issues.length : 0);
  }, 0);
  const errors = analysisData.errors || validation.errors || [];
  const warnings = analysisData.warnings || validation.warnings || [];
  const info = analysisData.info || validation.info || [];

  console.log('AnalysisDashboard data:', analysisData);
  console.log('stats:', stats);
  console.log('graph_analysis:', analysisData.graph_analysis);

  const getStatusIcon = () => {
    switch (status) {
      case 'good':
        return <CheckCircle className="status-icon good" size={48} />;
      case 'caution':
        return <AlertTriangle className="status-icon warning" size={48} />;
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
        return '회로가 정상입니다';
      case 'caution':
        return '일부 주의사항이 있습니다';
      case 'warning':
        return '검토가 필요합니다.';
      case 'error':
        return '검토가 필요합니다.';
      default:
        return '분석 완료';
    }
  };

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
            {/* 🆕 계층 구조 경고 메시지 */}
            {analysisData.hierarchical_warning && (
              <div className={`hierarchical-warning ${analysisData.hierarchical_warning.status?.ready_for_merge ? 'complete' : 'incomplete'}`}>
                <AlertTriangle size={20} />
                <div className="warning-content">
                  <h4>계층 구조 회로도 감지됨</h4>
                  <p>{analysisData.hierarchical_warning.message}</p>
                  {analysisData.hierarchical_warning.status?.missing_files && analysisData.hierarchical_warning.status.missing_files.length > 0 && (
                    <div className="missing-files">
                      <strong>필요한 파일:</strong>
                      <ul>
                        {analysisData.hierarchical_warning.status.missing_files.map(file => (
                          <li key={file}>{file}</li>
                        ))}
                      </ul>
                      <p className="instruction">위의 파일들을 함께 업로드하면 더 정확한 분석을 받을 수 있습니다.</p>
                    </div>
                  )}
                  {analysisData.hierarchical_warning.status?.ready_for_merge && (
                    <div className="merge-complete">
                      <p>모든 계층 파일을 수집했습니다. 통합 분석을 수행했습니다.</p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* 전체 상태 */}
            <div className="status-card">
              {getStatusIcon()}
              <div className="status-info">
                <h3>{getStatusText()}</h3>
                <div className="status-summary">
                  <span className="stat-item">
                    <strong>{summary?.total_components || 0}</strong> 개의 부품 구성 
                  </span>
                  <span className="stat-item error">
                    <strong>{summary?.error_count || 0}</strong> 개의 논리적 오류
                  </span>
                  <span className="stat-item warning">
                    <strong>{structuralErrorCount}</strong> 개의 구조적 오류
                  </span>
                </div>
              </div>
            </div>

            {/* 통계 */}
            {stats.component_types && (
              <div className="stats-card">
                <h4>부품 구성</h4>
                <div className="component-list">
                  {Object.entries(stats.component_types).map(([type, count]) => (
                    <div key={type} className="component-item">
                      <span className="component-type">{type}</span>
                      <span className="component-count">{count}개</span>
                    </div>
                  ))}
                </div>
                
                {/* 🆕 시각화 버튼 */}
                <button 
                  className="visualization-btn"
                  onClick={() => setShowStatisticsModal(true)}
                >
                  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor">
                    <rect x="3" y="3" width="7" height="7"/>
                    <rect x="14" y="3" width="7" height="7"/>
                    <rect x="14" y="14" width="7" height="7"/>
                    <rect x="3" y="14" width="7" height="7"/>
                  </svg>
                  <span>통계 그래프</span>
                </button>
              </div>
            )}

            {/* 🆕 논리적 오류 (KiCad ERC) */}
            {Object.values(logicalErrors).some(arr => arr?.length > 0) && (
              <div className="issues-card error-card">
                <h4>
                  <AlertCircle size={20} />
                  논리적 오류 (KiCad ERC 검증)
                </h4>
                <div style={{
                  maxHeight: '600px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {Object.entries(logicalErrors).map(([category, issues]) => 
                      Array.isArray(issues) && issues.map((error, idx) => (
                        <div key={`${category}-${idx}`} className="issue-item">
                          <div className="issue-header">
                            <span className="issue-location">{error.location}</span>
                            <span className="issue-title">{error.title}</span>
                          </div>
                          <p className="issue-message">{error.message}</p>
                          <p className="issue-suggestion">{error.suggestion}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* 🆕 구조적 오류 (IPC 표준) */}
            {Object.values(structuralErrors).some(arr => arr?.length > 0) && (
              <div className="issues-card warning-card">
                <h4>
                  <AlertTriangle size={20} />
                  구조적 오류 (IPC 표준 기반)
                </h4>
                <div style={{
                  maxHeight: '600px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {Object.entries(structuralErrors).map(([category, issues]) => 
                      Array.isArray(issues) && issues.map((error, idx) => (
                        <div key={`${category}-${idx}`} className="issue-item">
                          <div className="issue-header">
                            <span className="issue-location">{error.location}</span>
                            <span className="issue-title">{error.title}</span>
                          </div>
                          <p className="issue-message">{error.message}</p>
                          <p className="issue-suggestion">{error.suggestion}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* 호환성: 기존 errors 배열 (논리적/구조적 없을 때만) */}
            {errors.length > 0 && !Object.values(logicalErrors).some(arr => arr?.length > 0) && (
              <div className="issues-card error-card">
                <h4>
                  <AlertCircle size={20} />
                  오류 ({errors.length}개)
                </h4>
                <div style={{
                  maxHeight: '400px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {errors.map((error, idx) => (
                      <div key={idx} className="issue-item">
                        <div className="issue-header">
                          <span className="issue-location">{error.location}</span>
                          <span className="issue-title">{error.title}</span>
                        </div>
                        <p className="issue-message">{error.message}</p>
                        <p className="issue-suggestion">{error.suggestion}</p>
                      </div>
                    ))}
                  </div>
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
                      <p className="issue-suggestion">{item.suggestion}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* BOM */}
            {bom && bom.items && bom.items.length > 0 && (
              <div className="issues-card bom-card">
                <h4>
                  BOM (Bill of Materials) - {bom.total_quantity}개 부품
                </h4>
                <div style={{
                  maxHeight: '600px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {bom.items.map((item, idx) => (
                      <div key={idx} className="issue-item">
                        <div className="issue-header">
                          <span className="issue-location">{item.designators}</span>
                          <span className="issue-title">{item.type} - {item.value}</span>
                        </div>
                        <p className="issue-message">Package: {item.package} | Quantity: {item.quantity}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* 품질 점수 카드 - 강화 버전 */}
            {analysisData.quality_score && analysisData.quality_score.success && (
              <QualityScoreCard qualityScore={analysisData.quality_score} />
            )}

            {/* 🆕 통계 버튼 */}
            {(stats.component_types || stats) && (
              <button 
                className="visualization-btn"
                onClick={handleShowStatisticsModal}
                style={{
                  width: '100%',
                  padding: '12px',
                  backgroundColor: '#3b82f6',
                  color: '#fff',
                  border: 'none',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  fontSize: '14px',
                  fontWeight: '500',
                  marginTop: '16px'
                }}
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" style={{display: 'inline', marginRight: '8px'}}>
                  <rect x="3" y="3" width="7" height="7"/>
                  <rect x="14" y="3" width="7" height="7"/>
                  <rect x="14" y="14" width="7" height="7"/>
                  <rect x="3" y="14" width="7" height="7"/>
                </svg>
                통계 그래프 보기
              </button>
            )}

            {/* 🆕 그래프 시각화 버튼 */}
            {analysisData.graph_analysis ? (
              <button 
                className="graph-visualization-btn"
                onClick={handleShowGraphModal}
                style={{
                  width: '100%',
                  padding: '12px',
                  backgroundColor: '#ec4899',
                  color: '#fff',
                  border: 'none',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  fontSize: '14px',
                  fontWeight: '500',
                  marginTop: '16px'
                }}
              >
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" style={{display: 'inline', marginRight: '8px'}}>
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
                회로 시각화 그래프
              </button>
            ) : (
              <div style={{
                width: '100%',
                padding: '12px',
                backgroundColor: '#52525b',
                color: '#a1a1aa',
                border: 'none',
                borderRadius: '6px',
                fontSize: '14px',
                fontWeight: '500',
                marginTop: '16px',
                textAlign: 'center',
                cursor: 'not-allowed'
              }}>
                회로도(.sch)를 분석해야 그래프 시각화 가능
              </div>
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

      {/* 🆕 통계 시각화 모달 */}
      {showStatisticsModal && (
        <StatisticsModal
          stats={stats}
          validation={{
            logical_errors: logicalErrors,
            structural_errors: structuralErrors,
            errors,
            warnings,
            info
          }}
          onClose={() => setShowStatisticsModal(false)}
        />
      )}
    </>
  );
}