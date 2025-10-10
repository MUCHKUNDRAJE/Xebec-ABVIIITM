import { BrowserRouter, Routes, Route } from "react-router-dom";
import Home from "./page/Home";
import Debate from "./page/Debate";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
          <Route path="/Debate" element={<Debate />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
