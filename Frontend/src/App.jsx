import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./page/Home";
import Debate from "./page/Debate";
import Choose from "./page/choose";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
          <Route path="/Debate" element={<Debate />} />
            <Route path="/Choose" element={<Choose />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
