import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";
import { slotLabel } from "../lib/format";
import fixture from "./fixture.json";

afterEach(() => vi.restoreAllMocks());
const ok = (body: unknown = fixture) => new Response(JSON.stringify(body));

describe("dashboard", () => {
  it("shows a skeleton, then every section", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    expect(screen.getAllByLabelText("Loading results").length).toBeGreaterThan(0);
    await waitFor(() => expect(screen.getByRole("heading", { name: "Inside one incident" })).toBeTruthy());
    for (const h of [/A season of disputes/, /Week by week/, /The engagement/, /Every change is tested/]) {
      expect(screen.getByRole("heading", { name: h })).toBeTruthy();
    }
    expect(screen.getByRole("img", { name: /Wrong answers per week/ })).toBeTruthy();
  });

  it("switches incidents with the tabs", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    const tabs = await screen.findAllByRole("tab");
    fireEvent.click(tabs[1]!);
    await waitFor(() => expect(tabs[1]!.getAttribute("aria-selected")).toBe("true"));
    expect(screen.getByRole("tabpanel")).toBeTruthy();
  });

  it("explains a failed load and retries", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("", { status: 500 })).mockResolvedValue(ok());
    render(<App />);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    fireEvent.click(screen.getByText("Try again"));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Inside one incident" })).toBeTruthy());
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("shows empty states", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok({ ...fixture, cases: [], designs: [] }));
    render(<App />);
    await waitFor(() => expect(screen.getByText("No incidents in this snapshot")).toBeTruthy());
    expect(screen.getByText("No results yet")).toBeTruthy();
  });

  it("opens the ablations", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(ok());
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /ablations/ }));
    await waitFor(() => expect(screen.getByText(/without the evidence checks/)).toBeTruthy());
  });
});

describe("labels", () => {
  it("names stats in plain words", () => {
    expect(slotLabel("booked:Ana Popescu")).toBe("Booked: Ana Popescu");
    expect(slotLabel("score")).toBe("Regular-time score");
  });
});
