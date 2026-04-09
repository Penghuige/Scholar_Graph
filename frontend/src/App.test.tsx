import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it } from "vitest";

import App from "./App";

afterEach(() => {
  cleanup();
});

describe("App routes", () => {
  it("redirects / to the demo paper page", async () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText("论文详情页 Demo")).toBeTruthy();
  });

  it("renders the demo paper page directly", async () => {
    render(
      <MemoryRouter initialEntries={["/demo/paper"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findAllByRole("button", { name: "识别论文" })).toHaveLength(1);
  });

  it("renders the graph page empty state without query params", async () => {
    render(
      <MemoryRouter initialEntries={["/demo/graph"]}>
        <App />
      </MemoryRouter>,
    );

    expect(await screen.findByText("知识图谱分析页")).toBeTruthy();
    expect(screen.getByText(/请先从论文详情页传入 paper_id \/ doi \/ title/i)).toBeTruthy();
  });
});
