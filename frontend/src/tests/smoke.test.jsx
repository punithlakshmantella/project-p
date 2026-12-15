import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { ThemeProvider } from "../context/ThemeContext";
import { ToastProvider } from "../context/ToastContext";

vi.mock("../context/AuthContext", () => ({
  AuthProvider: ({ children }) => children,
  useAuth: () => ({
    user: null,
    loading: false,
    isStaff: false,
    isAdmin: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  }),
}));

describe("Frontend smoke tests", () => {
  it("renders Landing page with headline and CTA", () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={["/"]}>
            <AppRoutes />
          </MemoryRouter>
        </ToastProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Cloud-Based Automated Image Moderation Pipeline/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Create Free Account/i })).toBeInTheDocument();
  });

  it("renders Login and Register routes", () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={["/login"]}>
            <AppRoutes />
          </MemoryRouter>
        </ToastProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Sign in to GuardVision AI/i)).toBeInTheDocument();
  });

  it("renders 404 page for unknown paths", () => {
    render(
      <ThemeProvider>
        <ToastProvider>
          <MemoryRouter initialEntries={["/does-not-exist"]}>
            <AppRoutes />
          </MemoryRouter>
        </ToastProvider>
      </ThemeProvider>
    );
    expect(screen.getByText(/Page not found/i)).toBeInTheDocument();
  });
});
