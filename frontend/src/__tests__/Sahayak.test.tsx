import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { Emergency112Banner, PriorityBadge, VerificationBadge } from "../components/StatusBadges";
import { VerificationPanel } from "../components/VerificationPanel";

describe("SAHAYAK AI Core Safety & Verification UI", () => {
  it("renders India 112 emergency safety guardrail banner with accessible link", () => {
    render(<Emergency112Banner />);
    const alert = screen.getByRole("alert");
    expect(alert).toBeInTheDocument();
    const callLink = screen.getByRole("link", { name: /112/i });
    expect(callLink).toHaveAttribute("href", "tel:112");
  });

  it("renders distinct priority and verification badges", () => {
    render(
      <div>
        <PriorityBadge priority="critical" />
        <VerificationBadge status="CONFLICTING" />
      </div>
    );
    expect(screen.getByText("critical")).toBeInTheDocument();
    expect(screen.getByText("CONFLICTING")).toBeInTheDocument();
  });

  it("clearly distinguishes simulated vs unverified claims in Reality Verification Panel", () => {
    render(
      <VerificationPanel
        overallStatus="partially_verified"
        evidence={[
          {
            id: "1",
            claim: "Heavy rain 68 mm/hr",
            source: "SAHAYAK Demo Weather Feed",
            source_type: "simulated_feed",
            verification_status: "UNVERIFIED",
            timestamp: "2026-12-06T10:00:00Z",
            reliability_explanation: "Simulated demonstration feed; live API not connected.",
            is_simulated: true,
          },
        ]}
      />
    );
    expect(screen.getByText("Heavy rain 68 mm/hr")).toBeInTheDocument();
    expect(screen.getByText("SIMULATED")).toBeInTheDocument();
    expect(screen.getByText("UNVERIFIED")).toBeInTheDocument();
  });
});
