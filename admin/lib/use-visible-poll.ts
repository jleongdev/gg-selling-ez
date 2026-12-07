"use client";

import { useEffect, useState } from "react";

/**
 * True while the tab is visible. Use it to pause polling in background tabs.
 * Polling only while visible is the admin chat freshness rule in the plan.
 */
export function useDocumentVisible(): boolean {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const onChange = () => setVisible(!document.hidden);
    onChange();
    document.addEventListener("visibilitychange", onChange);
    return () => document.removeEventListener("visibilitychange", onChange);
  }, []);

  return visible;
}
