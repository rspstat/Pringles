import React, { useState } from 'react';
import { Upload, X, File, CheckCircle, AlertCircle, Send } from 'lucide-react';
import './FileUpload.css';
import { uploadFiles } from '../services/api';

export default function FileUpload({ onUploadComplete }) {
  const [isDragging, setIsDragging] = useState(false);
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadResults, setUploadResults] = useState([]);
  const [sendingToAI, setSendingToAI] = useState(false);

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    
    const droppedFiles = Array.from(e.dataTransfer.files);
    setFiles(prev => [...prev, ...droppedFiles]);
  };

  const handleFileSelect = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles(prev => [...prev, ...selectedFiles]);
  };

  const removeFile = (index) => {
    setFiles(prev => prev.filter((_, i) => i !== index));
  };

  // [수정 1] 파일 업로드 함수를 '일괄 전송' 방식으로 변경
  const uploadFilesHandler = async () => {
    if (files.length === 0) return;

    setUploading(true);
    setUploadResults([]);

    // 임시 룸 ID: 실제 앱에서는 props/context로 받아야 함
    const roomId = 'test-room-123';

    try {
      // Debug: show what will be appended
      try {
        const fd = new FormData();
        fd.append('room_id', roomId);
        files.forEach((f) => fd.append('files', f));
        for (let [k, v] of fd.entries()) {
          console.debug('Pending upload FormData:', k, v);
        }
      } catch (e) {
        console.debug('FormData debug failed:', e);
      }

      // use centralized API helper
      const res = await uploadFiles(roomId, files);
      
      // 전역 변수에 저장
      window.__lastFileUploadRes = res;
      
      console.log('Upload response:', res);
      console.log('Upload success flag:', res?.success);
      console.log('Upload data payload:', res?.data);
      if (res?.data) {
        console.log('Upload data keys:', Object.keys(res.data));
        console.log('Upload data analysis:', res.data.analysis);
        if (res.data.analysis) {
          console.log('Analysis keys:', Object.keys(res.data.analysis));
        }
      }

      if (res && res.success) {
        const analysisData = res.data?.analysis || {};
        console.log('Analysis data received:', analysisData);
        console.log('Analysis keys:', Object.keys(analysisData));
        
        // Create detailed result object with analysis data
        const result = {
          filename: '통합 분석 결과',
          status: 'success',
          data: analysisData,
          fileId: res.data?.id  // 파일 ID 저장 (AI 요청할 때 사용)
        };
        console.log('Setting upload results:', result);
        setUploadResults([result]);
        if (onUploadComplete) onUploadComplete(res.data);
        setFiles([]);
      } else {
        console.error('Upload failed:', res);
        setUploadResults([{ filename: '업로드 실패', status: 'error', error: res?.message || res?.error || '서버 오류' }]);
      }
    } catch (err) {
      console.error('업로드 핸들러 오류:', err);
      setUploadResults([{ filename: '네트워크 오류', status: 'error', error: err.message || '서버에 연결할 수 없습니다.' }]);
    } finally {
      setUploading(false);
    }
  };

  // AI에 분석 결과 기반 분석 요청
  const sendToAI = async (result) => {
    if (!result.fileId || !result.data) {
      alert('분석 데이터가 없습니다.');
      return;
    }

    setSendingToAI(true);
    try {
      const roomId = 'test-room-123';
      const message = `
파일 분석 결과를 바탕으로 해석해주세요.

[분석 결과]
- 총 문제: ${result.data.summary?.total_issues || 0}개
- 심각: ${result.data.summary?.total_critical || 0}개
- 에러: ${result.data.summary?.total_errors || 0}개
- 경고: ${result.data.summary?.total_warnings || 0}개

주요 문제들:
${(result.data.errors || []).slice(0, 3).map(e => `- ${e.title}: ${e.message}`).join('\n')}

이 결과들을 분석해서 설계 개선 방안을 제시해주세요.`;

      // 채팅으로 전송
      const response = await fetch('http://localhost:8000/api/chat/message/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ room_id: roomId, message })
      });

      if (!response.ok) {
        throw new Error('AI 요청 실패');
      }

      alert('AI 분석이 채팅방으로 전송되었습니다!');
    } catch (error) {
      console.error('AI 요청 오류:', error);
      alert('AI 분석 요청 중 오류가 발생했습니다: ' + error.message);
    } finally {
      setSendingToAI(false);
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  return (
    <div className="file-upload-container">
      {/* 드래그 앤 드롭 영역 */}
      <div
        className={`drop-zone ${isDragging ? 'dragging' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <Upload className="upload-icon" size={48} />
        <h3>파일을 드래그하거나 클릭하여 업로드</h3>
        {/* [수정 2] 안내 문구 및 accept 속성 업데이트 */}
        <p>KiCad 회로도(.kicad_sch)와 PCB(.kicad_pcb)를 함께 올리면 정확도가 올라갑니다.</p>
        <p>회로 파일 (.sch, .brd, .pdf, .png, .jpg, .svg)</p>
        
        <input
          type="file"
          multiple
          onChange={handleFileSelect}
          className="file-input"
          accept=".sch,.brd,.pdf,.png,.jpg,.jpeg,.svg"
        />
      </div>

      {/* 선택된 파일 목록 */}
      {files.length > 0 && (
        <div className="file-list">
          <h4>선택된 파일 ({files.length})</h4>
          {files.map((file, index) => (
            <div key={index} className="file-item">
              <File size={20} />
              <div className="file-info">
                <span className="file-name">{file.name}</span>
                <span className="file-size">{formatFileSize(file.size)}</span>
              </div>
              <button
                onClick={() => removeFile(index)}
                className="remove-button"
              >
                <X size={18} />
              </button>
            </div>
          ))}
          
          <button
            onClick={uploadFilesHandler}
            disabled={uploading}
            className="upload-button"
          >
            {uploading ? '업로드 중...' : '업로드 시작'}
          </button>
        </div>
      )}

      {/* 업로드 결과 */}
      {uploadResults.length > 0 && (
        <div className="upload-results">
          <h4>업로드 결과</h4>
          {uploadResults.map((result, index) => (
            <div
              key={index}
              className={`result-item ${result.status}`}
            >
              {result.status === 'success' ? (
                <CheckCircle size={20} className="success-icon" />
              ) : (
                <AlertCircle size={20} className="error-icon" />
              )}
              <div className="result-info">
                <span className="result-filename">{result.filename}</span>
                {result.status === 'error' && (
                  <span className="result-error">{result.error}</span>
                )}
                {result.status === 'success' && result.data && (
                  <div className="analysis-report" style={{ marginTop: '12px', paddingTop: '12px', borderTop: '1px solid #ddd' }}>
                    {/* 요약 정보 */}
                    {result.data.summary && (
                      <div style={{ marginBottom: '12px' }}>
                        <strong>분석 요약</strong>
                        <p style={{ margin: '4px 0', fontSize: '0.9em' }}>
                          에러: {result.data.summary.error_count || 0} | 
                          경고: {result.data.summary.warning_count || 0} | 
                          위험: {result.data.summary.critical_count || 0}
                        </p>
                        {result.data.summary.source && (
                          <p style={{ margin: '4px 0', fontSize: '0.9em', color: '#666' }}>
                            소스: {result.data.summary.source}
                          </p>
                        )}
                      </div>
                    )}
                    {/* 에러 목록 */}
                    {result.data.errors && result.data.errors.length > 0 && (
                      <div style={{ marginBottom: '12px' }}>
                        <strong>에러 목록</strong>
                        <ul style={{ margin: '6px 0', paddingLeft: '20px', fontSize: '0.85em' }}>
                          {result.data.errors.slice(0, 5).map((err, i) => (
                            <li key={i} style={{ color: '#d32f2f', marginBottom: '2px' }}>
                              {err.description || err.message || JSON.stringify(err).slice(0, 80)}
                            </li>
                          ))}
                          {result.data.errors.length > 5 && (
                            <li style={{ color: '#999' }}>... 및 {result.data.errors.length - 5}개 더</li>
                          )}
                        </ul>
                      </div>
                    )}
                    {/* 경고 목록 */}
                    {result.data.warnings && result.data.warnings.length > 0 && (
                      <div style={{ marginBottom: '12px' }}>
                        <strong>경고 목록</strong>
                        <ul style={{ margin: '6px 0', paddingLeft: '20px', fontSize: '0.85em' }}>
                          {result.data.warnings.slice(0, 3).map((warn, i) => (
                            <li key={i} style={{ color: '#f57c00', marginBottom: '2px' }}>
                              {warn.description || warn.message || JSON.stringify(warn).slice(0, 80)}
                            </li>
                          ))}
                          {result.data.warnings.length > 3 && (
                            <li style={{ color: '#999' }}>... 및 {result.data.warnings.length - 3}개 더</li>
                          )}
                        </ul>
                      </div>
                    )}
                    
                    {/* AI 분석 요청 버튼 */}
                    <div style={{ marginTop: '16px', paddingTop: '12px', borderTop: '1px solid #ddd' }}>
                      <button
                        onClick={() => sendToAI(result)}
                        disabled={sendingToAI}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px',
                          padding: '8px 16px',
                          backgroundColor: '#2563eb',
                          color: 'white',
                          border: 'none',
                          borderRadius: '6px',
                          cursor: sendingToAI ? 'not-allowed' : 'pointer',
                          opacity: sendingToAI ? 0.6 : 1,
                          fontSize: '0.9em',
                          fontWeight: '500'
                        }}
                      >
                        <Send size={16} />
                        {sendingToAI ? 'AI 분석 중...' : 'AI에 분석 요청'}
                      </button>
                      <p style={{ fontSize: '0.75em', color: '#666', marginTop: '6px' }}>
                        이 분석 결과를 바탕으로 AI가 상세한 해석을 제공합니다
                      </p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}