import React, { createContext, useContext, useState } from "react";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [regions, setRegions] = useState([]);
  const [lastRun, setLastRun] = useState(null); // { form, algorithm, result }

  const value = { regions, setRegions, lastRun, setLastRun };
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used within AppProvider");
  return ctx;
}
