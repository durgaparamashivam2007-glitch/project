import React, { createContext, useContext, useEffect, useState } from "react";
import {
  fetchCurrentUser,
  getStoredToken,
  loginRequest,
  setStoredToken,
} from "../services/api";

const AuthContext = createContext(null);

export function getDashboardPathForRole(role) {
  switch (role) {
    case "System Administrator":
      return "/sysadmin";
    case "Platform Admin":
      return "/platform-admin";
    case "School Admin":
      return "/school-admin";
    case "Teacher":
      return "/teacher";
    case "HOD":
      return "/hod";
    default:
      return "/login";
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;

    async function restoreSession() {
      const token = getStoredToken();
      if (!token) {
        if (isMounted) setLoading(false);
        return;
      }

      try {
        const currentUser = await fetchCurrentUser();
        if (isMounted) setUser(currentUser);
      } catch {
        setStoredToken(null);
        if (isMounted) setUser(null);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    restoreSession();
    return () => {
      isMounted = false;
    };
  }, []);

  async function login(identifier, password) {
    const response = await loginRequest(identifier, password);
    setStoredToken(response.access_token);
    setUser(response.user);
    return response.user;
  }

  function logout() {
    setStoredToken(null);
    setUser(null);
  }

  function updateUser(nextUser) {
    if (nextUser) {
      setUser(nextUser);
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, updateUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return context;
}
