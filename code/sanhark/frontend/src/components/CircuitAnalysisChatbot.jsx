import React, { useState, useEffect } from 'react';
import { MessageSquare, Search, Library, Code, Zap, Menu, Send, Mic, Paperclip, ChevronRight, ChevronDown } from 'lucide-react';
import './CircuitAnalysisChatbot.css';
import LoginModal from './LoginModal';
import ChatHistory from './ChatHistory';
import { createChatRoom, getChatRooms, sendMessage, getMessages, deleteChatRoom, updateChatRoomName } from '../services/api';
import { sendMessageStream } from '../services/api';
import { uploadFile } from '../services/api';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import 'katex/dist/katex.min.css';
import Storage from './Storage';

export default function CircuitAnalysisChatbot() {
  const [messages, setMessages] = useState([]);
  const [inputValue, setInputValue] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [loginModalOpen, setLoginModalOpen] = useState(false);
  const [currentChatId, setCurrentChatId] = useState(null);
  const [sidebarWidth, setSidebarWidth] = useState(260);
  const [isResizing, setIsResizing] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [isGenerating, setIsGenerating] = useState(false);
  const textareaRef = React.useRef(null);
  const [storageOpen, setStorageOpen] = useState(false);

  const [showChatHistory, setShowChatHistory] = useState(() => {
  const saved = localStorage.getItem('showChatHistory');
    return saved !== null ? JSON.parse(saved) : true; // 기본값 true
  });
  const [chatHistory, setChatHistory] = useState([]);

  useEffect(() => {
    loadChatRooms();
  }, []);

  const loadChatRooms = async () => {
    try {
      const response = await getChatRooms();
      if (response.success) {
        const formattedChats = await Promise.all(response.data.map(async room => {
          let preview = '';
          try {
            const messagesResponse = await getMessages(room.id);
            if (messagesResponse.success && messagesResponse.data.length > 0) {
              const firstUserMessage = messagesResponse.data.find(msg => msg.role === 'user');
              if (firstUserMessage) {
                let content = firstUserMessage.content;
                
                // 파일명 추출
                let filePrefix = '';
                if (content.includes('[첨부된 파일]')) {
                  const fileMatches = content.match(/- (.+?):/g);
                  if (fileMatches) {
                    const fileNames = fileMatches.map(match => 
                      match.replace('- ', '').replace(':', '').trim()
                    ).join(', ');
                    filePrefix = ` 📎 ${fileNames}`;
                  }
                  content = content.split('[첨부된 파일]')[0].trim();
                }
                
                preview = content + filePrefix;
              }
            }
          } catch (error) {
            console.error('미리보기 로드 실패:', error);
          }
          
          return {
            id: room.id,
            title: room.name || '새 채팅',
            preview: preview.slice(0, 80) || '채팅을 시작해보세요',  // 기본값 추가
            createdAt: room.created_at,
            messages: []
          };
        }));
        setChatHistory(formattedChats);
      }
    } catch (error) {
      console.error('채팅방 목록 로드 실패:', error);
    }
  };
  
  const handleSendMessage = async () => {
    if (!inputValue.trim()) return;
    
    // 채팅방이 없으면 자동 생성
    let chatId = currentChatId;
    if (!chatId) {
      try {
        const response = await createChatRoom('', '');
        if (response.success) {
          chatId = response.data.id;
          setCurrentChatId(chatId);
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          setChatHistory(prev => [newChat, ...prev]);
          setShowChatHistory(true);
        } else {
          alert('채팅방 생성에 실패했습니다.');
          return;
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방 생성에 실패했습니다.');
        return;
      }
    }
    
    const userMessage = inputValue;
    setInputValue('');
    
    // textarea 높이 초기화
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
    
    setIsGenerating(true);

    // 사용자 메시지 표시 (파일명 포함)
    let displayMessage = userMessage;
    if (uploadedFiles.length > 0) {
      const fileList = uploadedFiles.map(f => `\`${f.name}\``).join(', ');
      displayMessage = `${userMessage}\n\n📎${fileList}`;
    }

    setMessages(prev => [...prev, { text: displayMessage, sender: 'user' }]);
    
    setMessages(prev => [...prev, { text: '', sender: 'ai', streaming: true }]);
    const aiMessageIndex = messages.length + 1;
    
    try {
      let fullResponse = '';
      let messageWithFiles = userMessage;
      if (uploadedFiles.length > 0) {
        messageWithFiles += '\n\n[첨부된 파일]\n';
        uploadedFiles.forEach(file => {
          const cleanUrl = file.url.split('?')[0];
          messageWithFiles += `- ${file.name}: ${cleanUrl}\n`;
        });
      }
      
      await sendMessageStream(chatId, messageWithFiles, (chunk) => {
        fullResponse += chunk;
        setMessages(prev => 
          prev.map((msg, idx) => 
            idx === aiMessageIndex ? { ...msg, text: fullResponse } : msg
          )
        );
      });
      
      setUploadedFiles([]);
      setMessages(prev => 
        prev.map((msg, idx) => 
          idx === aiMessageIndex ? { ...msg, streaming: false } : msg
        )
      );
      
      // 첫 메시지인 경우 제목 생성 (파일 정보 제외)
      if (messages.length === 0) {
        const newTitle = userMessage.slice(0, 30) + (userMessage.length > 30 ? '...' : '');
        
        // 미리보기 생성 (파일명 포함)
        let previewText = userMessage;
        if (uploadedFiles.length > 0) {
          const fileList = uploadedFiles.map(f => f.name).join(', ');
          previewText = `📎 ${fileList} - ${userMessage}`;
        }
        
        await updateChatRoomName(chatId, newTitle);
        setChatHistory(prev => 
          prev.map(chat => 
            chat.id === chatId 
              ? { ...chat, title: newTitle, preview: previewText.slice(0, 50) }
              : chat
          )
        );
      }
      
    } catch (error) {
      console.error('메시지 전송 실패:', error);
      setMessages(prev => prev.filter(msg => !msg.streaming));
    } finally {
      setIsGenerating(false);
    }
  };
  
  const handleStopGenerating = () => {
    setIsGenerating(false);
    setMessages(prev => prev.filter(msg => !msg.streaming));
  };

  const handleFileClick = async () => {
    // 채팅방이 없으면 자동 생성
    let chatId = currentChatId;
    if (!chatId) {
      try {
        const response = await createChatRoom('', '');
        if (response.success) {
          chatId = response.data.id;
          setCurrentChatId(chatId);
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          setChatHistory(prev => [newChat, ...prev]);
          setShowChatHistory(true);
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방을 생성할 수 없습니다.');
        return;
      }
    }
    
    // 파일 업로드 트리거
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.txt,.pdf,.sch,.brd,.png,.jpg,.jpeg';
    input.onchange = async (e) => {
      const file = e.target.files[0];
      if (file && chatId) {
        try {
          const response = await uploadFile(chatId, file);
          if (response.success) {
            setUploadedFiles(prev => [...prev, {
              id: response.data.id,
              name: file.name,
              url: response.data.url
            }]);
          }
        } catch (error) {
          console.error('파일 업로드 실패:', error);
        }
      }
    };
    input.click();
  };

  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  const handleSelectChat = async (chatId) => {
    setCurrentChatId(chatId);
    
    try {
      const response = await getMessages(chatId);
      if (response.success) {
        const formattedMessages = response.data.map(msg => {
          let content = msg.content;
          
          // [첨부된 파일] 섹션 처리
          if (msg.role === 'user' && content.includes('[첨부된 파일]')) {
            // 사용자 텍스트 추출
            const userTextMatch = content.match(/^([\s\S]*?)\n\n\[첨부된 파일\]/);
            const userText = userTextMatch ? userTextMatch[1].trim() : '';
            
            // 파일명 추출
            const fileLines = content.match(/- (.+?):/g);
            if (fileLines) {
              const fileNames = fileLines.map(line => {
                const fileName = line.replace(/^- /, '').replace(/:.*$/, '').trim();
                return `\`${fileName}\``;
              }).join(', ');
              
              content = `${userText}\n\n📎${fileNames}`;
            }
          }
          
          return {
            text: content,
            sender: msg.role === 'user' ? 'user' : 'ai'
          };
        });
        setMessages(formattedMessages);
      }
    } catch (error) {
      console.error('메시지 로드 실패:', error);
    }
  };

  const handleDeleteChat = async (chatId) => {
    try {
      await deleteChatRoom(chatId);
      setChatHistory(prev => prev.filter(chat => chat.id !== chatId));
      if (currentChatId === chatId) {
        setCurrentChatId(null);
        setMessages([]);
      }
    } catch (error) {
      console.error('채팅방 삭제 실패:', error);
    }
  };

  const handleNewChat = async () => {
    try {
      const response = await createChatRoom('', '');
      
      if (response.success) {
        const newChat = {
          id: response.data.id,
          title: '새 채팅',
          preview: '',
          createdAt: response.data.created_at,
          messages: []
        };
        
        // 순서 중요: 먼저 상태 초기화
        setMessages([]);
        setUploadedFiles([]);
        setCurrentChatId(newChat.id);
        setChatHistory(prev => [newChat, ...prev]);
        setShowChatHistory(true);
      }
    } catch (error) {
      console.error('새 채팅 생성 실패:', error);
    }
  };
  
  const handleDragEnter = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    
    const files = Array.from(e.dataTransfer.files);
    console.log('📥 드롭된 파일:', files);
    
    // 채팅방이 없으면 자동 생성
    let chatId = currentChatId;
    console.log('현재 채팅방 ID:', chatId);
    
    if (!chatId) {
      console.log('📝 새 채팅방 생성 중...');
      try {
        const response = await createChatRoom('', '');
        console.log('채팅방 생성 응답:', response);
        
        if (response.success) {
          chatId = response.data.id;
          console.log('✅ 생성된 채팅방 ID:', chatId);
          
          const newChat = {
            id: chatId,
            title: '새 채팅',
            preview: '',
            createdAt: response.data.created_at,
            messages: []
          };
          
          setChatHistory(prev => [newChat, ...prev]);
          setCurrentChatId(chatId);
          setShowChatHistory(true);
        } else {
          alert('채팅방 생성에 실패했습니다.');
          return;
        }
      } catch (error) {
        console.error('자동 채팅방 생성 실패:', error);
        alert('채팅방을 생성할 수 없습니다.');
        return;
      }
    }
    
    // 파일 업로드
    console.log('📤 파일 업로드 시작, chatId:', chatId);
    for (const file of files) {
      try {
        console.log('업로드 중:', file.name);
        const response = await uploadFile(chatId, file);
        console.log('업로드 응답:', response);
        
        if (response.success) {
          setUploadedFiles(prev => [...prev, {
            id: response.data.id,
            name: file.name,
            url: response.data.url
          }]);
          console.log('✅ 파일 업로드 성공:', file.name, response.data.url);
        } else {
          console.error('❌ 업로드 실패:', response);
        }
      } catch (error) {
        console.error('❌ 파일 업로드 에러:', file.name, error);
      }
    }
  };

  // 채팅창 자동 높이 조절
  const handleInputChange = (e) => {
    setInputValue(e.target.value);
    
    // textarea 높이 자동 조절
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = textareaRef.current.scrollHeight + 'px';
    }
  };

  // 리사이저 관련 함수 추가
  const startResizing = React.useCallback(() => {
    setIsResizing(true);
  }, []);

  const stopResizing = React.useCallback(() => {
    setIsResizing(false);
  }, []);

  const resize = React.useCallback(
    (mouseMoveEvent) => {
      if (isResizing) {
        const newWidth = mouseMoveEvent.clientX;
        if (newWidth >= 200 && newWidth <= 500) {
          setSidebarWidth(newWidth);
        }
      }
    },
    [isResizing]
  );

  React.useEffect(() => {
    window.addEventListener('mousemove', resize);
    window.addEventListener('mouseup', stopResizing);
    return () => {
      window.removeEventListener('mousemove', resize);
      window.removeEventListener('mouseup', stopResizing);
    };
  }, [resize, stopResizing]);

  return (
    <div className={`chatbot-container ${isResizing ? 'resizing' : ''}`}>
      {/* 사이드바 */}
      <div 
        className={`sidebar ${sidebarOpen ? 'open' : 'closed'}`}
        style={{ width: sidebarOpen ? `${sidebarWidth}px` : '0' }}
      >
        <div className="sidebar-header">
          <div className="logo">
            <Zap className="logo-icon" />
            <span className="logo-text">Circuit AI</span>
          </div>
        </div>
        
        <div className="sidebar-menu">
          <button className="menu-item" onClick={handleNewChat}>
            <MessageSquare className="menu-icon" />
            <span>새 채팅</span>
          </button>
          
          <button className="menu-item">
            <Search className="menu-icon" />
            <span>채팅 검색</span>
          </button>

          <button className="menu-item">
            <Code className="menu-icon" />
            <span>Code</span>
          </button>
          
          <button className="menu-item" onClick={() => setStorageOpen(true)}>
            <Library className="menu-icon" />
            <span>저장소</span>
          </button>
          
          <button className="menu-item">
            <Zap className="menu-icon" />
            <span>프로젝트</span>
          </button>
          
          <div className="menu-divider">
            <button 
              className="menu-item-small hca-button"
              onClick={() => setShowChatHistory(!showChatHistory)}
            >
              <span>HCA</span>
              {showChatHistory ? (
                <ChevronDown className="ml-auto" size={16} />
              ) : (
                <ChevronRight className="ml-auto" size={16} />
              )}
            </button>
            
            {/* 채팅 히스토리 표시 */}
            {showChatHistory && (
              <div className="chat-history-container">
                <ChatHistory
                  chats={chatHistory}
                  onSelectChat={handleSelectChat}
                  onDeleteChat={handleDeleteChat}
                  currentChatId={currentChatId}
                />
              </div>
            )}
          </div>
        </div>
        
        <div className="sidebar-footer">
          <div 
            className="user-profile"
            onClick={() => setLoginModalOpen(true)}
          >
            <div className="user-avatar">HG</div>
            <div className="user-info">
              <div className="user-name">Hong gildong</div>
              <div className="user-plan">Plus</div>
            </div>
          </div>
        </div>
      </div>

      {/* 리사이저 - 사이드바 밖에 위치! */}
      {sidebarOpen && (
        <div
          className="sidebar-resizer"
          onMouseDown={startResizing}
        />
      )}

      {/* 메인 컨텐츠 */}
      <div className="main-content">
        {/* 헤더 */}
        <div className="header">
          <div className="header-left">
            <button 
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="header-button"
            >
              <Menu size={20} />
            </button>
            <button className="header-button">
              <MessageSquare size={20} />
            </button>
            <div className="header-title">
              <span className="title-text">Circuit AI</span>
              <span className="title-version">1.0</span>
              <svg className="dropdown-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
              </svg>
            </div>
          </div>
          <button className="header-button">
            <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 5v.01M12 12v.01M12 19v.01M12 6a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2zm0 7a1 1 0 110-2 1 1 0 010 2z" />
            </svg>
          </button>
        </div>

        {/* 채팅 영역 */}
        <div className="chat-area">
          {messages.length === 0 ? (
            <div className="empty-state">
              <h1 className="welcome-text">도움이 필요하신가요?</h1>
            </div>
          ) : (
            <div className="messages-container">
              {messages.map((msg, idx) => (
                <div key={idx} className={`message ${msg.sender}`}>
                  <div className="message-bubble">
                    {msg.streaming && !msg.text ? (
                      <span className="loading-dots">
                        <Zap className="loading-icon" size={24} />
                      </span>
                    ) : (
                      <ReactMarkdown
                        remarkPlugins={[remarkMath]}
                        rehypePlugins={[rehypeKatex]}
                      >
                        {msg.text}
                      </ReactMarkdown>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 입력 영역 */}
        <div className="input-area">
          <div className="input-wrapper">
            {/* 업로드된 파일 표시 */}
            {uploadedFiles.length > 0 && (
              <div className="uploaded-files-preview">
                {uploadedFiles.map((file, idx) => (
                  <div key={idx} className="file-chip">
                    <Paperclip size={14} />
                    <span>{file.name}</span>
                    <button 
                      onClick={() => setUploadedFiles(prev => prev.filter((_, i) => i !== idx))}
                      className="remove-file"
                    >
                      ×
                    </button>
                  </div>
                ))}
              </div>
            )}
            
            <div className="input-container">
              <button 
                className="input-button left"
                onClick={handleFileClick}
                title="파일 첨부"
              >
                <Paperclip size={20} />
              </button>
              
              <textarea
                ref={textareaRef}
                value={inputValue}
                onChange={handleInputChange}
                onKeyPress={handleKeyPress}
                placeholder="Circuit AI에게 무엇이든 물어보세요"
                className="text-input"
                onDragEnter={handleDragEnter}
                onDragLeave={handleDragLeave}
                onDragOver={handleDragOver}
                onDrop={handleDrop}
                rows="1"
                style={{ resize: 'none', overflow: 'hidden' }}
              />
              
              <div className="input-actions">
                <button className="input-button">
                  <Mic size={20} />
                </button>
                {isGenerating ? (
                  <button 
                    className="input-button stop-generating"
                    onClick={handleStopGenerating}
                    title="답변 중지"
                  >
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor">
                      <rect x="6" y="6" width="12" height="12" rx="2"></rect>
                    </svg>
                  </button>
                ) : inputValue.trim() ? (
                  <button 
                    onClick={handleSendMessage}
                    className="send-button"
                  >
                    <Send size={20} />
                  </button>
                ) : null}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* 로그인 모달 */}
      <LoginModal 
        isOpen={loginModalOpen} 
        onClose={() => setLoginModalOpen(false)} 
      />

      {/* 저장소 */}
      {storageOpen && (
        <Storage 
          onSelectChat={handleSelectChat}
          onClose={() => setStorageOpen(false)}
        />
      )}
    </div>
  );
}