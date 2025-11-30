import React, { useState } from 'react';
import { AlertCircle, CheckCircle, AlertTriangle, Info, X } from 'lucide-react';
import './AnalysisDashboard.css';
import GraphVisualizationModal from './Graphvisualizationmodal';
import QualityScoreCard from './QualityScoreCard';
import './QualityScoreCard.css';
import StatisticsModal from './StatisticsModal';
import './StatisticsModal.css';

export default function AnalysisDashboard({ analysisData, onClose }) {
  const [showAllBom, setShowAllBom] = useState(false);
  const [showGraphModal, setShowGraphModal] = useState(false);
  const [showStatisticsModal, setShowStatisticsModal] = useState(false);


  if (!analysisData || !analysisData.success) {
    return null;
  }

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
        return '⚠️ 검토가 필요합니다.';
      case 'error':
        return '🚨 검토가 필요합니다.';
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
                    <strong>📊 {summary?.total_components || 0}</strong> 개의 부품 구성 
                  </span>
                  <span className="stat-item error">
                    <strong>🚨 {summary?.error_count || 0}</strong> 개의 논리적 오류
                  </span>
                  <span className="stat-item warning">
                    <strong>⚠️ {summary?.warning_count || 0}</strong> 개의 구조적 오류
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
            {validation?.logical_errors && Object.values(validation.logical_errors).some(arr => arr?.length > 0) && (
              <div className="issues-card error-card">
                <h4>
                  <AlertCircle size={20} />
                  🚨 논리적 오류 (KiCad ERC 검증)
                </h4>
                <div style={{
                  maxHeight: '600px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {Object.entries(validation.logical_errors).map(([category, issues]) => 
                      issues?.map((error, idx) => (
                        <div key={`${category}-${idx}`} className="issue-item">
                          <div className="issue-header">
                            <span className="issue-location">{error.location}</span>
                            <span className="issue-title">{error.title}</span>
                          </div>
                          <p className="issue-message">{error.message}</p>
                          <p className="issue-suggestion">💡 {error.suggestion}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* 🆕 구조적 오류 (IPC 표준) */}
            {validation?.structural_errors && Object.values(validation.structural_errors).some(arr => arr?.length > 0) && (
              <div className="issues-card warning-card">
                <h4>
                  <AlertTriangle size={20} />
                  ⚠️ 구조적 오류 (IPC 표준 기반)
                </h4>
                <div style={{
                  maxHeight: '600px',
                  overflowY: 'auto'
                }}>
                  <div className="issues-list">
                    {Object.entries(validation.structural_errors).map(([category, issues]) => 
                      issues?.map((error, idx) => (
                        <div key={`${category}-${idx}`} className="issue-item">
                          <div className="issue-header">
                            <span className="issue-location">{error.location}</span>
                            <span className="issue-title">{error.title}</span>
                          </div>
                          <p className="issue-message">{error.message}</p>
                          <p className="issue-suggestion">💡 {error.suggestion}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* 호환성: 기존 errors 배열 (논리적/구조적 없을 때만) */}
            {errors.length > 0 && !validation?.logical_errors && (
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
                        <p className="issue-suggestion">💡 {error.suggestion}</p>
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
                    maxHeight: '600px',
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

            {/* 품질 점수 카드 - 강화 버전 */}
            {analysisData.quality_score && analysisData.quality_score.success && (
              <QualityScoreCard qualityScore={analysisData.quality_score} />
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
                <span>시각화 그래프</span>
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

      {/* 🆕 통계 시각화 모달 */}
      {showStatisticsModal && (
        <StatisticsModal
          stats={parsed_data?.statistics}
          validation={validation}
          onClose={() => setShowStatisticsModal(false)}
        />
      )}
    </>
  );
}