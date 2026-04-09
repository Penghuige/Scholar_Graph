import ReactECharts from "echarts-for-react";

import type { GraphEdge, GraphNode } from "../types";

type GraphViewProps = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  selectedPaperId?: string;
  onNodeClick: (nodeId: string) => void;
  onNodeDoubleClick?: (nodeId: string) => void;
};

export function GraphView({ nodes, edges, selectedPaperId, onNodeClick, onNodeDoubleClick }: GraphViewProps) {
  const option = {
    backgroundColor: "transparent",
    animationDurationUpdate: 400,
    tooltip: {
      trigger: "item",
      backgroundColor: "rgba(255,255,255,0.96)",
      borderColor: "#d7dfeb",
      textStyle: {
        color: "#1f2937"
      }
    },
    series: [
      {
        type: "graph",
        layout: "force",
        roam: true,
        draggable: true,
        layoutAnimation: true,
        force: {
          repulsion: 520,
          edgeLength: [120, 260],
          gravity: 0.03,
          friction: 0.2
        },
        label: {
          show: true,
          color: "#4b5563",
          formatter: "{b}",
          fontSize: 11
        },
        lineStyle: {
          color: "rgba(126, 149, 158, 0.25)",
          opacity: 0.28,
          curveness: 0.05
        },
        emphasis: {
          focus: "adjacency"
        },
        data: nodes.map((node) => ({
          id: node.id,
          name: node.label,
          value: node.score,
          symbolSize: selectedPaperId === node.id ? node.size + 4 : node.size,
          itemStyle: {
            color: node.isSeed ? "#c95aa5" : node.color,
            opacity: node.isSeed ? 0.96 : 0.78,
            borderColor: selectedPaperId === node.id ? "#2f3a45" : "rgba(47,58,69,0.08)",
            borderWidth: selectedPaperId === node.id ? 2 : 1
          }
        })),
        links: edges.map((edge) => ({
          source: edge.source,
          target: edge.target,
          value: edge.weight,
          lineStyle: {
            width: Math.max(0.8, edge.weight * 2.4),
            opacity: 0.12 + edge.weight * 0.28
          }
        }))
      }
    ]
  };

  return (
    <div className="graph-shell">
      <ReactECharts
        option={option}
        style={{ width: "100%", height: "100%" }}
        onEvents={{
          click: (params: { data?: { id?: string } }) => {
            if (params.data?.id) {
              onNodeClick(params.data.id);
            }
          },
          dblclick: (params: { data?: { id?: string } }) => {
            if (params.data?.id) {
              onNodeDoubleClick?.(params.data.id);
            }
          }
        }}
      />
    </div>
  );
}
