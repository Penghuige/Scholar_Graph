import { useEffect, useRef } from "react";
import * as echarts from "echarts";

export interface TimelineChartProps {
  nodes: Array<{ id: string; year?: number | null }>;
  activeYear: number | null;
  onYearSelect: (year: number | null) => void;
}

export default function TimelineChart({ nodes, activeYear, onYearSelect }: TimelineChartProps) {
  const chartRef = useRef<HTMLDivElement>(null);
  const chartInstance = useRef<echarts.ECharts | null>(null);

  const yearCounts: Record<number, number> = {};
  for (const node of nodes) {
    if (node.year !== undefined && node.year !== null) {
      yearCounts[node.year] = (yearCounts[node.year] || 0) + 1;
    }
  }

  const years = Object.keys(yearCounts)
    .map(Number)
    .sort((a, b) => a - b);

  // Initialize chart once; always call this before any early returns
  if (chartRef.current && !chartInstance.current) {
    chartInstance.current = echarts.init(chartRef.current, undefined, { renderer: "canvas" });
  }

  useEffect(() => {
    if (!chartInstance.current) return;

    const option: echarts.EChartsOption = {
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        formatter: (params: unknown) => {
          const p = (params as Array<{ name: string | number; value: number }>)[0];
          return `${p.name}<br/>论文数: ${p.value}`;
        },
      },
      grid: { left: 48, right: 16, top: 8, bottom: 32 },
      xAxis: {
        type: "category",
        data: years,
        axisLabel: { fontSize: 11 },
        name: "年份",
        nameLocation: "end",
        nameGap: 4,
        nameTextStyle: { fontSize: 11 },
      },
      yAxis: {
        type: "value",
        name: "论文数",
        nameTextStyle: { fontSize: 11 },
        axisLabel: { fontSize: 10 },
      },
      series: [
        {
          type: "bar",
          data: years.map((year) => ({
            value: yearCounts[year],
            itemStyle: {
              color: activeYear === year ? "#c95aa5" : "#2aa9ba",
              borderRadius: [4, 4, 0, 0],
            },
          })),
          barMaxWidth: 40,
          emphasis: { itemStyle: { color: "#c95aa5" } },
        },
      ],
    };

    chartInstance.current.setOption(option, true);

    const handleResize = () => chartInstance.current?.resize();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, [years, activeYear, yearCounts]);

  useEffect(() => {
    if (!chartInstance.current) return;
    chartInstance.current.setOption({
      series: [
        {
          data: years.map((year) => ({
            value: yearCounts[year],
            itemStyle: {
              color: activeYear === year ? "#c95aa5" : "#2aa9ba",
              borderRadius: [4, 4, 0, 0],
            },
          })),
        },
      ],
    });
  }, [activeYear, years, yearCounts]);

  return (
    <div className="cp-timeline-chart">
      {years.length === 0 ? (
        <div className="cp-timeline-empty">当前图谱暂无年份数据。</div>
      ) : (
        <div ref={chartRef} style={{ width: "100%", height: 120 }} />
      )}
    </div>
  );
}
