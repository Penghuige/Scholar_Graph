import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { expandGraph, getGraphAnalysis } from "../api/client";
import { BookmarkButton } from "../components/BookmarkButton";
import { GraphView } from "../components/GraphView";
import { PaperDetailPanel } from "../components/PaperDetail";
import { PaperList } from "../components/PaperList";
import TimelineChart from "../components/TimelineChart";
import { applyGraphFilters } from "../lib/graphFilters";
import { buildPaperRefQuery, readPaperRef } from "../lib/paperRef";
import type {
  GraphAnalysisResponse,
  GraphFilters,
  GraphNode,
  GraphResponse,
  PaperCard,
  PaperDetail,
} from "../types";

const DEFAULT_FILTERS: GraphFilters = {
  nodeLimit: 32,
  minYear: undefined,
  strongOnly: false,
  sameCommunityOnly: false,
  sortBy: "score",
};

export function DemoGraphPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const currentRef = readPaperRef(searchParams);
  const hasInputRef = Boolean(currentRef.paperId || currentRef.doi || currentRef.title);

  const [filters, setFilters] = useState<GraphFilters>(DEFAULT_FILTERS);
  const [graph, setGraph] = useState<GraphAnalysisResponse | null>(null);
  const [selectedPaperId, setSelectedPaperId] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(false);
  const [expandingNodeId, setExpandingNodeId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [timelineCollapsed, setTimelineCollapsed] = useState(false);
  const [activeYear, setActiveYear] = useState<number | null>(null);

  // Citation path highlight
  const highlightPath = searchParams.get("highlight_path")?.split(",").filter(Boolean) ?? [];

  useEffect(() => {
    if (!hasInputRef) {
      setGraph(null);
      setSelectedPaperId(undefined);
      setError(null);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);

    void getGraphAnalysis(currentRef, { k: 40, minEdgeWeight: 0.26 })
      .then((result) => {
        if (!active) {
          return;
        }
        setGraph(result);
        setSelectedPaperId(result.resolvedSeed.id);
      })
      .catch((loadError) => {
        if (!active) {
          return;
        }
        setGraph(null);
        setSelectedPaperId(undefined);
        setError(loadError instanceof Error ? loadError.message : "知识图谱分析失败");
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [currentRef.doi, currentRef.paperId, currentRef.title, hasInputRef]);

  const filteredGraph = graph
    ? applyGraphFilters(graph, { ...filters, year: activeYear ?? undefined }, selectedPaperId || graph.resolvedSeed.id)
    : { nodes: [], edges: [], rankedPapers: [] };

  const selectedPaper = pickSelectedPaper(graph, selectedPaperId);

  async function handleExpand(nodeId: string) {
    if (!graph || expandingNodeId) {
      return;
    }

    setExpandingNodeId(nodeId);
    setError(null);

    try {
      const expanded = await expandGraph(graph.resolvedSeed.id, nodeId);
      setGraph((current) => (current ? mergeGraphAnalysis(current, expanded) : current));
      setSelectedPaperId(nodeId);
    } catch (expandError) {
      setError(expandError instanceof Error ? expandError.message : "局部扩图失败");
    } finally {
      setExpandingNodeId(null);
    }
  }

  function handleComparePaper(targetId: string) {
    if (!graph) return;
    navigate(`/demo/compare?paperA=${encodeURIComponent(graph.resolvedSeed.id)}&paperB=${encodeURIComponent(targetId)}`);
  }

  return (
    <div className="cp-page">
      <header className="cp-topbar">
        <div className="cp-brand">ScholarNet Demo</div>
        <div className="cp-search-wrap cp-search-wrap--single">
          <div className="demo-route-note">
            <strong>知识图谱分析页</strong>
            <span>同一篇论文的分析结果会优先复用缓存。单击节点查看详情，双击节点扩展局部图谱。</span>
          </div>
        </div>
        <nav className="cp-actions">
          <button onClick={() => navigate(`/demo/paper${buildPaperRefQuery(currentRef)}`)} type="button">
            返回论文详情
          </button>
        </nav>
      </header>

      <section className="cp-subbar">
        <div className="cp-subbar-title">{graph?.resolvedSeed.title || "知识图谱分析 Demo"}</div>
        <div className="cp-tabset">
          <Link className="cp-nav-link" to={`/demo/paper${buildPaperRefQuery(currentRef)}`}>
            模拟详情页
          </Link>
          <button className="active" type="button">
            知识图谱页
          </button>
        </div>
      </section>

      <section className="cp-toolbar">
        <label>
          节点数
          <input
            type="range"
            min={10}
            max={50}
            step={2}
            value={filters.nodeLimit}
            onChange={(event) =>
              setFilters((current) => ({ ...current, nodeLimit: Number(event.target.value) }))
            }
          />
          <span>{filters.nodeLimit}</span>
        </label>

        <label>
          最小年份
          <input
            type="number"
            placeholder="如 2018"
            value={filters.minYear ?? ""}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                minYear: event.target.value ? Number(event.target.value) : undefined,
              }))
            }
          />
        </label>

        <label>
          排序
          <select
            value={filters.sortBy}
            onChange={(event) =>
              setFilters((current) => ({
                ...current,
                sortBy: event.target.value as GraphFilters["sortBy"],
              }))
            }
          >
            <option value="score">综合分</option>
            <option value="year">年份</option>
            <option value="citedByCount">引用量</option>
          </select>
        </label>

        <button
          className={`cp-filter ${filters.strongOnly ? "active" : ""}`}
          onClick={() => setFilters((current) => ({ ...current, strongOnly: !current.strongOnly }))}
          type="button"
        >
          只看强相关边
        </button>

        <button
          className={`cp-filter ${filters.sameCommunityOnly ? "active" : ""}`}
          onClick={() =>
            setFilters((current) => ({ ...current, sameCommunityOnly: !current.sameCommunityOnly }))
          }
          type="button"
        >
          只看同社区
        </button>

        <button className="cp-filter" onClick={() => setFilters(DEFAULT_FILTERS)} type="button">
          重置视图
        </button>
      </section>

      {error ? <div className="cp-error">{error}</div> : null}

      <section className={`cp-timeline ${timelineCollapsed ? "cp-collapsed" : ""}`}>
        <button
          className="cp-timeline-toggle"
          onClick={() => setTimelineCollapsed((c) => !c)}
          type="button"
          aria-expanded={!timelineCollapsed}
        >
          <span>论文时间线</span>
          <span className="cp-toggle-icon">{timelineCollapsed ? "▶" : "▼"}</span>
        </button>
        {!timelineCollapsed && (
          <div className="cp-timeline-body">
            <TimelineChart
              nodes={filteredGraph.nodes}
              activeYear={activeYear}
              onYearSelect={(year) => setActiveYear(year)}
            />
            {activeYear !== null && (
              <button
                className="cp-reset-year"
                onClick={() => setActiveYear(null)}
                type="button"
              >
                显示全部
              </button>
            )}
          </div>
        )}
      </section>

      {activeYear !== null && (
        <div className="cp-year-chip">
          {activeYear}年
          <button onClick={() => setActiveYear(null)} type="button" aria-label="清除年份筛选">
            ×
          </button>
        </div>
      )}

      <main className="cp-layout">
        <PaperList
          title="相关论文"
          papers={filteredGraph.rankedPapers}
          selectedPaperId={selectedPaperId}
          onSelectPaper={(paperId) => setSelectedPaperId(paperId)}
          onComparePaper={handleComparePaper}
          emptyMessage={
            hasInputRef
              ? "当前没有可展示的相关论文。可以切换年份或节点数后再看。"
              : "请先从论文详情页传入 paper_id / doi / title。"
          }
        />

        <section className="cp-center">
          <div className="cp-center-head">
            <div>
              <strong>知识图谱视图</strong>
              <span>
                {loading
                  ? "正在生成图谱..."
                  : expandingNodeId
                    ? `正在围绕节点 ${expandingNodeId} 扩展局部图谱...`
                    : "图谱已做稀疏化处理，优先保留高权重关系与每个节点的主连接边。"}
              </span>
            </div>
            <div className="cp-legend">
              <span className="legend-dot seed" />
              <span>Seed</span>
              <span className="legend-dot related" />
              <span>Related</span>
            </div>
          </div>

          <div className="cp-graph-panel">
            {graph ? (
              <GraphView
                nodes={filteredGraph.nodes}
                edges={filteredGraph.edges}
                selectedPaperId={selectedPaperId}
                onNodeClick={(nodeId) => setSelectedPaperId(nodeId)}
                onNodeDoubleClick={(nodeId) => void handleExpand(nodeId)}
                highlightPath={highlightPath}
              />
            ) : (
              <div className="cp-empty-graph">
                <p>
                  {hasInputRef
                    ? "正在等待图谱分析结果。"
                    : "请先从模拟学者网论文详情页进入，或在 URL 中传入 paper_id / doi / title。"}
                </p>
              </div>
            )}
          </div>
        </section>

        <PaperDetailPanel
          paper={selectedPaper}
          onOpenSource={(url) => window.open(url, "_blank", "noopener,noreferrer")}
          emptyMessage="先在左侧列表或中间图谱中选择一篇论文，右侧会展示该节点的基本信息和推荐说明。"
          showBookmark={true}
          onCompare={selectedPaper && graph ? (paperId) => {
            navigate(`/demo/compare?paperA=${encodeURIComponent(graph.resolvedSeed.id)}&paperB=${encodeURIComponent(paperId)}`);
          } : undefined}
          onBuildGraph={(paperId) => navigate(`/demo/graph?paper_id=${encodeURIComponent(paperId)}`)}
        />
      </main>
    </div>
  );
}

function pickSelectedPaper(
  graph: GraphAnalysisResponse | null,
  selectedPaperId: string | undefined,
): PaperDetail | PaperCard | null {
  if (!graph) {
    return null;
  }

  const activeId = selectedPaperId || graph.resolvedSeed.id;
  if (activeId === graph.resolvedSeed.id) {
    return graph.resolvedSeed;
  }

  return graph.rankedPapers.find((paper) => paper.id === activeId) ?? null;
}

function mergeGraphAnalysis(current: GraphAnalysisResponse, expanded: GraphResponse): GraphAnalysisResponse {
  const nodeMap = new Map<string, GraphNode>();
  current.nodes.forEach((node) => nodeMap.set(node.id, node));
  expanded.nodes.forEach((node) => nodeMap.set(node.id, node));

  const paperMap = new Map<string, PaperCard | PaperDetail>();
  paperMap.set(current.resolvedSeed.id, current.resolvedSeed);
  current.rankedPapers.forEach((paper) => paperMap.set(paper.id, paper));
  if (expanded.seed.id !== current.resolvedSeed.id) {
    paperMap.set(expanded.seed.id, expanded.seed);
  }
  expanded.rankedPapers.forEach((paper) => paperMap.set(paper.id, paper));

  const edgeMap = new Map<string, GraphResponse["edges"][number]>();
  [...current.edges, ...expanded.edges].forEach((edge) => {
    const key = [edge.source, edge.target].sort().join("::") + `::${edge.relationType}`;
    edgeMap.set(key, edge);
  });

  const mergedNodes = Array.from(nodeMap.values());
  const mergedEdges = Array.from(edgeMap.values());
  const mergedCommunities = mergedNodes.reduce<Record<number, string[]>>((acc, node) => {
    acc[node.community] = [...(acc[node.community] || []), node.id];
    return acc;
  }, {});
  const rankedPapers = Array.from(paperMap.values()).filter((paper) => paper.id !== current.resolvedSeed.id);
  const scores = mergedNodes.map((node) => node.score);

  return {
    ...current,
    nodes: mergedNodes,
    edges: mergedEdges,
    communities: mergedCommunities,
    rankedPapers,
    stats: {
      nodeCount: mergedNodes.length,
      edgeCount: mergedEdges.length,
      maxScore: scores.length ? Math.max(...scores) : 0,
      minScore: scores.length ? Math.min(...scores) : 0,
    },
  };
}
