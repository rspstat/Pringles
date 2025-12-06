import React, { useState, useEffect } from 'react';
import { ChevronDown, ChevronRight, FileText, MessageSquare, Trash2, X } from 'lucide-react';
import './Storage.css';
import { getChatRooms, getStorageFiles, deleteStorageFile, getFileContent, getMessages, getFileAnalysis } from '../services/api';

export default function Storage({ onSelectChat, onClose, onShowAnalysis }) {
  const [expandedSections, setExpandedSections] = useState({
    chats: false,
    files: false
  });
  const [chatHistory, setChatHistory] = useState([]);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingContent, setLoadingContent] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
  try {
    setLoading(true);
    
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
    setLoadingContent(true);
    
    try {
        if (file.has_analysis) {
            const analysisResponse = await getFileAnalysis(file.id);
            if (analysisResponse.success && analysisResponse.data) {
                let parsedData = analysisResponse.data;
                if (typeof parsedData === 'string') {
                    parsedData = JSON.parse(parsedData);
                }
                
                // 중첩된 validation 구조 펼치기
                if (parsedData.validation && !parsedData.logical_errors) {
                    const validation = parsedData.validation;
                    parsedData = {
                        ...parsedData,
                        logical_errors: validation.logical_errors || {},
                        structural_errors: validation.structural_errors || {},
                        errors: validation.errors || [],
                        warnings: validation.warnings || [],
                        info: validation.info || [],
                        summary: parsedData.summary || validation.summary || {}
                    };
                }
                
                // parsed_data에 통계/ BOM/ 그래프/품질점수가 있는 경우 top-level로 올리기
                try {
                    const pd = parsedData.parsed_data || {};
                    if (!parsedData.statistics && pd.statistics) {
                        parsedData.statistics = pd.statistics;
                    }
                    if (!parsedData.bom && pd.bom) {
                        parsedData.bom = pd.bom;
                    }
                    if (!parsedData.graph_analysis && pd.graph_analysis) {
                        parsedData.graph_analysis = pd.graph_analysis;
                    }
                    if (!parsedData.quality_score && parsedData.quality_score == null && pd.quality_score) {
                        parsedData.quality_score = pd.quality_score;
                    }
                } catch (e) {
                    console.warn('정규화 중 parsed_data lifting 실패:', e);
                }
                
                console.log('분석 결과 로드됨:', parsedData);
                onClose();
                if (onShowAnalysis) {
                    onShowAnalysis(parsedData);
                }
            } else {
                alert('분석 결과를 찾을 수 없습니다.');
            }
        } else {
            alert('이 파일은 분석 결과가 없습니다.');
        }
    } catch (error) {
        console.error('파일 또는 분석 로드 오류:', error);
        alert('오류가 발생했습니다.');
    } finally {
        setLoadingContent(false);
    }
    };

    const handleDeleteFile = async (fileId, e) => {
    e.stopPropagation();
    
    const file = uploadedFiles.find(f => f.id === fileId);
    if (!confirm(`"${file.display_name}" 파일을 삭제하시겠습니까?`)) return;
    
    const response = await deleteStorageFile(fileId);
    if (response.success) {
        setUploadedFiles(prev => prev.filter(f => f.id !== fileId));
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
        <div className="storage-section">
          <button className="section-header" onClick={() => toggleSection('files')}>
            <div className="section-title">
              {expandedSections.files ? <ChevronDown size={20} /> : <ChevronRight size={20} />}
              <FileText size={20} />
              <span>업로드된 파일 분석 리포트 내역</span>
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
    </div>
  );
}