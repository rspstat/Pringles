import React, { useState, useEffect } from 'react';
import { ChevronDown, ChevronRight, FileText, MessageSquare, Trash2, X } from 'lucide-react';
import './Storage.css';
import { getChatRooms, getStorageFiles, deleteStorageFile, getFileContent, getMessages, getFileAnalysis } from '../services/api';

export default function Storage({ onSelectChat, onClose }) {
  const [expandedSections, setExpandedSections] = useState({
    chats: false,
    files: false
  });
  const [chatHistory, setChatHistory] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileContent, setFileContent] = useState('');
  const [analysisData, setAnalysisData] = useState(null);
  const [loadingContent, setLoadingContent] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
  try {
    setLoading(true);
    
    // 채팅방 로드
    const chatsResponse = await getChatRooms();
        if (chatsResponse.success) {
        const chatsWithPreviews = await Promise.all(
            chatsResponse.data.map(async (chat) => {
            let preview = '';
            try {
                const messagesResponse = await getMessages(chat.id);
                if (messagesResponse.success && messagesResponse.data.length > 0) {
                const firstMsg = messagesResponse.data.find(m => m.role === 'user');
                if (firstMsg) {
                    let content = firstMsg.content;
                    
                    // 파일명 추출
                    let fileNames = '';
                    if (content.includes('[첨부된 파일]')) {
                    const fileMatches = content.match(/- (.+?):/g);
                    if (fileMatches) {
                        fileNames = ' ' + fileMatches.map(match =>
                        match.replace('- ', '').replace(':', '').trim()
                        ).join(', ') + ' - ';
                    }
                    content = content.split('[첨부된 파일]')[0].trim();
                    }
                    
                    preview = content + fileNames;
                }
                }
            } catch (e) {
                console.error('미리보기 로드 실패:', e);
            }
            return { ...chat, description: preview.slice(0, 50) || '채팅을 시작해보세요' };
            })
        );
        setChatHistory(chatsWithPreviews);
        }
        
        // 파일 로드
        const filesResponse = await getStorageFiles();
        if (filesResponse.success) {
        setUploadedFiles(filesResponse.data);
        }
    } catch (error) {
        console.error('데이터 로드 실패:', error);
    } finally {
        setLoading(false);
    }
    };

  const toggleSection = (section) => {
    setExpandedSections(prev => ({ ...prev, [section]: !prev[section] }));
  };

  const handleChatClick = (chatId) => {
    onSelectChat(chatId);
    onClose();
  };

    const handleFileClick = async (file) => {
    setSelectedFile(file);
    setLoadingContent(true);
    setFileContent('');
    setAnalysisData(null);
    
    try {
        // 분석 결과 조회 (파일에 analysis가 있는 경우)
        if (file.has_analysis) {
            const analysisResponse = await getFileAnalysis(file.id);
            if (analysisResponse.success && analysisResponse.data) {
                // data가 문자열이면 파싱, 객체면 그대로 사용
                let parsedData = analysisResponse.data;
                if (typeof parsedData === 'string') {
                    parsedData = JSON.parse(parsedData);
                }
                setAnalysisData(parsedData);
                console.log('분석 결과 로드됨:', parsedData);
            } else {
                console.warn('분석 결과 없음:', analysisResponse.error);
                setFileContent('분석 결과를 찾을 수 없습니다.');
            }
        } else {
            // 분석이 없으면 파일 내용 표시
            const response = await getFileContent(file.id);
            setFileContent(response.success ? response.content : '파일을 불러올 수 없습니다.');
        }
    } catch (error) {
        console.error('파일 또는 분석 로드 오류:', error);
        setFileContent('오류가 발생했습니다.');
    } finally {
        setLoadingContent(false);
    }
    };

    const handleDeleteFile = async (fileId, e) => {  // fileName → fileId
    e.stopPropagation();
    
    const file = uploadedFiles.find(f => f.id === fileId);
    if (!confirm(`"${file.display_name}" 파일을 삭제하시겠습니까?`)) return;
    
    const response = await deleteStorageFile(fileId);
    if (response.success) {
        setUploadedFiles(prev => prev.filter(f => f.id !== fileId));
        if (selectedFile?.id === fileId) {
        setSelectedFile(null);
        }
    } else {
        alert('파일 삭제에 실패했습니다.');
    }
    };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('ko-KR', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getFileIcon = (filename) => {
    const ext = filename.split('.').pop().toLowerCase();
    const icons = {
      'sch': '[SCH]', 'brd': '[BRD]', 'pdf': '[PDF]', 'txt': '[TXT]',
      'png': '[IMG]', 'jpg': '[IMG]', 'jpeg': '[IMG]'
    };
    return icons[ext] || '[FILE]';
  };

  if (loading) {
    return (
      <div className="storage-container">
        <div className="storage-header">
          <h2>저장소</h2>
          <button onClick={onClose} className="close-button">✕</button>
        </div>
        <div className="storage-loading">로딩 중...</div>
      </div>
    );
  }

  return (
    <div className="storage-container">
      <div className="storage-header">
        <h2>저장소</h2>
        <button onClick={onClose} className="close-button">✕</button>
      </div>

      <div className="storage-content">
                {/* 업로드된 파일 */}
        <div className="storage-section">
          <button className="section-header" onClick={() => toggleSection('files')}>
            <div className="section-title">
              {expandedSections.files ? <ChevronDown size={20} /> : <ChevronRight size={20} />}
              <FileText size={20} />
              <span>업로드된 파일</span>
              <span className="count">({uploadedFiles.length})</span>
            </div>
          </button>

          {expandedSections.files && (
            <div className="section-content">
              {uploadedFiles.length === 0 ? (
                <div className="empty-state">
                  <FileText size={48} className="empty-icon" />
                  <p>업로드된 파일이 없습니다</p>
                </div>
              ) : (
                <div className="file-list">
                  {uploadedFiles.map((file) => (
                    <div key={file.id || file.name} className="file-item" onClick={() => handleFileClick(file)}>
                      <span className="file-icon">{getFileIcon(file.display_name || file.name)}</span>
                      <div className="file-info">
                        <div className="file-name">{file.display_name || file.name}</div>
                      </div>
                      <button className="delete-btn" onClick={(e) => handleDeleteFile(file.id, e)} title="파일 삭제">
                            <Trash2 size={16} />
                        </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
        
        {/* 채팅 내역 */}
        <div className="storage-section">
          <button className="section-header" onClick={() => toggleSection('chats')}>
            <div className="section-title">
              {expandedSections.chats ? <ChevronDown size={20} /> : <ChevronRight size={20} />}
              <MessageSquare size={20} />
              <span>채팅 내역</span>
              <span className="count">({chatHistory.length})</span>
            </div>
          </button>

          {expandedSections.chats && (
            <div className="section-content">
              {chatHistory.length === 0 ? (
                <div className="empty-state">
                  <MessageSquare size={48} className="empty-icon" />
                  <p>채팅 내역이 없습니다</p>
                </div>
              ) : (
                <div className="chat-list">
                  {chatHistory.map((chat) => (
                    <div key={chat.id} className="chat-item" onClick={() => handleChatClick(chat.id)}>
                      <MessageSquare size={20} className="chat-icon" />
                      <div className="chat-info">
                        <div className="chat-title">{chat.name || '새 채팅'}</div>
                        <div className="chat-preview">{chat.description}</div>
                        <div className="chat-date">{formatDate(chat.created_at)}</div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 파일 뷰어 */}
      {selectedFile && (
        <div className="file-viewer-overlay" onClick={() => setSelectedFile(null)}>
          <div className="file-viewer" onClick={(e) => e.stopPropagation()}>
            <div className="file-viewer-header">
              <div className="file-viewer-title">
                <span className="file-icon">{getFileIcon(selectedFile.display_name || selectedFile.name)}</span>
                <span>{selectedFile.display_name || selectedFile.name}</span>
              </div>
              <button className="close-button" onClick={() => setSelectedFile(null)}>
                <X size={20} />
              </button>
            </div>
            <div className="file-viewer-content">
              {loadingContent ? (
                <div className="file-loading">로딩 중...</div>
              ) : analysisData ? (
                // 분석 결과 표시
                <div className="analysis-report">
                  {analysisData.summary && (
                    <div className="analysis-summary">
                      <h3>분석 요약</h3>
                      <p>{analysisData.summary}</p>
                    </div>
                  )}
                  
                  {analysisData.errors && analysisData.errors.length > 0 && (
                    <div className="analysis-section errors">
                      <h4>에러 ({analysisData.errors.length})</h4>
                      {analysisData.errors.slice(0, 5).map((error, i) => (
                        <div key={i} className="analysis-item">
                          <strong>{error.message || error.title}</strong>
                          {error.location && <p>위치: {error.location}</p>}
                          {error.suggestion && <p>{error.suggestion}</p>}
                        </div>
                      ))}
                      {analysisData.errors.length > 5 && <p>... 외 {analysisData.errors.length - 5}개</p>}
                    </div>
                  )}
                  
                  {analysisData.warnings && analysisData.warnings.length > 0 && (
                    <div className="analysis-section warnings">
                      <h4>경고 ({analysisData.warnings.length})</h4>
                      {analysisData.warnings.slice(0, 3).map((warning, i) => (
                        <div key={i} className="analysis-item">
                          <strong>{warning.message || warning.title}</strong>
                          {warning.location && <p>위치: {warning.location}</p>}
                          {warning.suggestion && <p>{warning.suggestion}</p>}
                        </div>
                      ))}
                      {analysisData.warnings.length > 3 && <p>... 외 {analysisData.warnings.length - 3}개</p>}
                    </div>
                  )}
                  
                  {analysisData.info && analysisData.info.length > 0 && (
                    <div className="analysis-section info">
                      <h4>정보 ({analysisData.info.length})</h4>
                      {analysisData.info.slice(0, 3).map((item, i) => (
                        <div key={i} className="analysis-item">
                          <strong>{item.message || item.title}</strong>
                          {item.location && <p>위치: {item.location}</p>}
                        </div>
                      ))}
                      {analysisData.info.length > 3 && <p>... 외 {analysisData.info.length - 3}개</p>}
                    </div>
                  )}
                </div>
              ) : (
                <pre>{fileContent}</pre>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}