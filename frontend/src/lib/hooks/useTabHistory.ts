"use client";

import { useEffect, useState } from "react";

/**
 * Synchronise l'onglet/section actif avec l'URL (?tab=...) et sessionStorage.
 * Permet d'utiliser les flèches Retour/Avancer du navigateur et de ne pas
 * revenir au tableau de bord par défaut après avoir quitté et rouvert le site.
 */
export function useTabHistory(key: string, defaultTab: string) {
  const [tab, setTabState] = useState<string>(() => {
    if (typeof window === "undefined") return defaultTab;
    const fromUrl = new URLSearchParams(window.location.search).get(key);
    if (fromUrl) return fromUrl;
    return window.sessionStorage.getItem(`equiz:${key}`) || defaultTab;
  });

  useEffect(() => {
    const syncFromUrl = () => {
      const fromUrl = new URLSearchParams(window.location.search).get(key);
      if (fromUrl) {
        setTabState(fromUrl);
        window.sessionStorage.setItem(`equiz:${key}`, fromUrl);
      } else {
        setTabState(defaultTab);
      }
    };

    window.addEventListener("popstate", syncFromUrl);
    return () => window.removeEventListener("popstate", syncFromUrl);
  }, [key, defaultTab]);

  const setTab = (next: string) => {
    setTabState(next);
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(`equiz:${key}`, next);
      const url = new URL(window.location.href);
      url.searchParams.set(key, next);
      window.history.pushState({ [key]: next }, "", url.toString());
    }
  };

  return [tab, setTab] as const;
}
