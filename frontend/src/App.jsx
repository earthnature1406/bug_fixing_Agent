import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { motion, AnimatePresence } from 'framer-motion';
import { Code, Bug, CheckCircle, RefreshCcw, Terminal, AlertCircle, Play } from 'lucide-react';

const API_URL = 'http://localhost:8000';

function App() {
  const [code, setCode] = useState('def calculate_sum(a, b)\n  result = a + b\n  return result\n\nif x = 10:\n  print("Hello")\n\nsum == 5');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchInitialCode();
  }, []);

  const fetchInitialCode = async () => {
    try {
      const response = await axios.get(`${API_URL}/code`);
      setCode(response.data.code);
    } catch (err) {
      console.error("Failed to fetch initial code", err);
    }
  };

  const handleDebug = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await axios.post(`${API_URL}/debug`, { code });
      setResult(response.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to connect to the backend agent. Make sure the FastAPI server is running on port 8000.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <header className="header">
        <div className="logo">
          <Bug size={32} />
          <span>Antigravity Debugger</span>
        </div>
        <div className="status-badge status-success">
          Backend: Online
        </div>
      </header>

      <main className="main-grid">
        <motion.div 
          className="card"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5 }}
        >
          <h2 className="card-title">
            <Terminal size={20} color="#6366f1" />
            Source Code
          </h2>
          <div className="editor-container">
            <textarea
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="Paste your buggy code here..."
              spellCheck="false"
            />
          </div>
          <button 
            className="btn-primary" 
            onClick={handleDebug}
            disabled={loading || !code.trim()}
          >
            {loading ? (
              <>
                <div className="loader"></div>
                Analyzing with CrewAI...
              </>
            ) : (
              <>
                <Play size={18} />
                Run Debugger
              </>
            )}
          </button>
        </motion.div>

        <motion.div 
          className="card"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
        >
          <h2 className="card-title">
            <CheckCircle size={20} color="#10b981" />
            Agent Analysis
          </h2>
          
          <AnimatePresence mode="wait">
            {!result && !loading && !error && (
              <motion.div 
                key="empty"
                className="empty-state"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <Code size={48} />
                <p>Run the debugger to see AI-powered fixes and analysis.</p>
              </motion.div>
            )}

            {loading && (
              <motion.div 
                key="loading"
                className="empty-state"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <RefreshCcw size={48} className="spin" />
                <p>Agents are collaborating to fix your code...</p>
              </motion.div>
            )}

            {error && (
              <motion.div 
                key="error"
                className="empty-state"
                style={{ color: 'var(--error)' }}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                <AlertCircle size={48} />
                <p>{error}</p>
              </motion.div>
            )}

            {result && !loading && (
              <motion.div 
                key="results"
                className="results-panel"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <div className="result-item">
                  <div className="result-label">Status</div>
                  <div className={`status-badge ${result.test_results?.status === 'Success' ? 'status-success' : 'status-error'}`}>
                    {result.test_results?.status || 'Unknown'}
                  </div>
                </div>

                <div className="result-item">
                  <div className="result-label">Detected Error</div>
                  <div className="result-value" style={{ color: result.error_found === 'None' ? 'var(--text-muted)' : 'var(--error)' }}>
                    {result.error_found}
                  </div>
                </div>

                <div className="result-item">
                  <div className="result-label">Proposed Fix</div>
                  <div className="fixed-code-container">
                    {result.fixed_code}
                  </div>
                </div>

                <div className="result-item">
                  <div className="result-label">Agent Insights</div>
                  <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', lineHeight: '1.5' }}>
                    {result.test_results?.message}
                  </p>
                </div>

                <div className="result-item">
                  <div className="result-label">Raw Agent Summary</div>
                  <div className="fixed-code-container" style={{ fontSize: '0.75rem', opacity: 0.8 }}>
                    {result.agent_summary}
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>
      </main>
      
      <style>{`
        .spin {
          animation: spin 2s linear infinite;
        }
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}

export default App;
