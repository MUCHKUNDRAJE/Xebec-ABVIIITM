import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./page/Home";
import Debate from "./page/Debate";
import Choose from "./page/choose";
import GroupDesscussion from "./page/GroupDesscussion";
import Reportpage from "./components/reusable/report";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
          <Route path="/Debate" element={<Debate />} />
            <Route path="/Choose" element={<Choose />} />
            <Route path="/Group" element={<GroupDesscussion />} />
            <Route path="/Report" element={<Reportpage />} />
            
      </Routes>
    </BrowserRouter>
  );
}

export default App;
