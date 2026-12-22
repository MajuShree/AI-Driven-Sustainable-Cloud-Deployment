import React from "react";
import { Routes, Route } from "react-router-dom";
import NavBar from "./components/NavBar.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Regions from "./pages/Regions.jsx";
import Migration from "./pages/Migration.jsx";
import Trees from "./pages/Trees.jsx";

export default function App() {
  return (
    <div className="app-shell">
      <NavBar />
      <div className="page">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/regions" element={<Regions />} />
          <Route path="/migration" element={<Migration />} />
          <Route path="/trees" element={<Trees />} />
        </Routes>
      </div>
    </div>
  );
}
