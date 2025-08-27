import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';

const AICallDialer = () => {
  const [phoneNumber, setPhoneNumber] = useState('');
  const [initialMessage, setInitialMessage] = useState('');
  const [isCalling, setIsCalling] = useState(false);
  const [callStatus, setCallStatus] = useState('');
  const [conversation, setConversation] = useState([]);
  const [error, setError] = useState('');
  const [currentCallSid, setCurrentCallSid] = useState('');
  const messagesEndRef = useRef(null);
  const ws = useRef(null);

  const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || 'http://localhost:8000';
  const WS_URL = BACKEND_URL.replace('http', 'ws') + '/ws';

  useEffect(() => {
    // Connect to WebSocket
    ws.current = new WebSocket(WS_URL);
    
    ws.current.onopen = () => {
      console.log('WebSocket connected');
    };
    
    ws.current.onmessage = (event) => {
    try {
        const message = JSON.parse(event.data);
        console.log('Received message:', message);
        
        // Handle different message types
        if (message.type === 'call_status') {
        // Update call status when call ends
        if (message.status !== 'in-progress') {
            setIsCalling(false);
            setCallStatus(`Call ${message.status}`);
        }
        } else {
        // Add message to conversation
        setConversation(prev => [...prev, {
            speaker: message.speaker,
            message: message.message,
            timestamp: new Date(message.timestamp).toLocaleTimeString()
        }]);
        }
    } catch (error) {
        console.error('Error parsing WebSocket message:', error);
    }
    };

    const endCall = async () => {
        try {
            await axios.post(`${BACKEND_URL}/end_call`, {
            call_sid: currentCallSid
            });
            setIsCalling(false);
            setCallStatus('Call ended');
        } catch (err) {
            console.error('Error ending call:', err);
            setError('Error ending call');
        }
    };
    
    ws.current.onclose = () => {
      console.log('WebSocket disconnected');
    };
    
    return () => {
      if (ws.current) {
        ws.current.close();
      }
    };
  }, []);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [conversation]);

  const makeCall = async (e) => {
    e.preventDefault();
    if (!phoneNumber || !initialMessage) {
      setError('Please enter both phone number and initial message');
      return;
    }

    setIsCalling(true);
    setCallStatus('Initiating call...');
    setError('');
    setConversation([]);
    
    try {
      const response = await axios.post(`${BACKEND_URL}/call`, {
        to_number: phoneNumber.replace(/\D/g, ''), // Send only digits
        message: initialMessage
      }, {
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
        }
      });

      if (response.data.status === 'call initiated') {
        setCallStatus('Call initiated successfully');
        setCurrentCallSid(response.data.call_sid);
        
        // Add initial AI message to conversation
        setConversation([{
          speaker: 'AI',
          message: response.data.ai_text,
          timestamp: new Date().toLocaleTimeString()
        }]);
      } else {
        setError(response.data.message || 'Failed to initiate call');
        setIsCalling(false);
      }
    } catch (err) {
      console.error('Call error:', err);
      setError(err.response?.data?.message || 'Error making call');
      setIsCalling(false);
    }
  };

  const formatPhoneNumber = (value) => {
    const phoneNumber = value.replace(/\D/g, '');
    
    if (phoneNumber.length < 4) return phoneNumber;
    if (phoneNumber.length < 7) {
      return `(${phoneNumber.slice(0, 3)}) ${phoneNumber.slice(3)}`;
    }
    return `(${phoneNumber.slice(0, 3)}) ${phoneNumber.slice(3, 6)}-${phoneNumber.slice(6, 10)}`;
  };

  const handlePhoneChange = (e) => {
    setPhoneNumber(e.target.value);
  };

  return (
    <div className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-8">
          <div className="card">
            <div className="card-header bg-primary text-white">
              <h3 className="mb-0">AI Phone Call Dialer</h3>
            </div>
            
            <div className="card-body">
              <form onSubmit={makeCall} className="mb-4">
                <div className="form-group">
                  <label htmlFor="phoneNumber">Phone Number</label>
                  <input
                    type="text"
                    className="form-control"
                    id="phoneNumber"
                    placeholder="Enter phone number (e.g., (123) 456-7890)"
                    value={phoneNumber}
                    onChange={handlePhoneChange}
                    disabled={isCalling}
                    required
                  />
                </div>
                
                <div className="form-group">
                  <label htmlFor="initialMessage">Initial Message</label>
                  <textarea
                    className="form-control"
                    id="initialMessage"
                    rows="3"
                    placeholder="Enter the initial message for the AI to say"
                    value={initialMessage}
                    onChange={(e) => setInitialMessage(e.target.value)}
                    disabled={isCalling}
                    required
                  ></textarea>
                </div>
                
                {error && (
                  <div className="alert alert-danger" role="alert">
                    {error}
                  </div>
                )}
                
                {callStatus && (
                  <div className="alert alert-info" role="alert">
                    {callStatus}
                  </div>
                )}
                
                <button 
                  type="submit" 
                  className="btn btn-primary btn-block"
                  disabled={isCalling}
                >
                  {isCalling ? 'Calling...' : 'Make AI Call'}
                </button>
                
              </form>
              
              <div className="conversation-container" style={{ maxHeight: '400px', overflowY: 'auto' }}>
                <h5>Conversation</h5>
                
                {conversation.length === 0 ? (
                  <p className="text-muted text-center py-3">
                    No conversation yet. Make a call to start the conversation.
                  </p>
                ) : (
                  <div className="conversation">
                    {conversation.map((msg, index) => (
                      <div 
                        key={index} 
                        className={`d-flex mb-3 ${msg.speaker === 'AI' ? 'justify-content-start' : 'justify-content-end'}`}
                      >
                        <div 
                          className={`p-3 rounded ${msg.speaker === 'AI' ? 'bg-light text-dark' : 'bg-primary text-white'}`}
                          style={{ maxWidth: '75%' }}
                        >
                          <div className="font-weight-bold">{msg.speaker}</div>
                          <div>{msg.message}</div>
                          <small className="text-muted">{msg.timestamp}</small>
                        </div>
                      </div>
                    ))}
                    <div ref={messagesEndRef} />
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default AICallDialer;