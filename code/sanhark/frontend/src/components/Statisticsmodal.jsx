import React from 'react';
import { X } from 'lucide-react';
import { ComponentDistributionChart, ErrorDistributionChart } from './Statisticscharts';
import './StatisticsCharts.css';

export default function StatisticsModal({ stats, validation, onClose }) {
  return (
    <div className="statistics-modal-overlay" onClick={onClose}>
      <div className="statistics-modal-container" onClick={(e) => e.stopPropagation()}>
        <div className="statistics-modal-header">
          <h2>📊 통계 시각화</h2>
          <button className="close-btn" onClick={onClose}>
            <X size={24} />
          </button>
        </div>

        <div className="statistics-modal-content">
          <div className="charts-grid">
            {/* 부품 구성 파이 차트 */}
            {stats && stats.component_types && (
              <ComponentDistributionChart stats={stats} />
            )}
            
            {/* 오류 분포 도넛 차트 */}
            {validation && (
              <ErrorDistributionChart validation={validation} />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}