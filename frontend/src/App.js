import './App.css';
import AICallDialer from './components/AICallDialer';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/ai-call" element={<AICallDialer />} />
      </Routes>
    </Router>
  );
}

export default App;
