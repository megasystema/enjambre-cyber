<template>
  <div class="cy-graph" ref="box">
    <svg ref="svg"></svg>
    <div class="legend">
      <template v-if="showState">
        <span style="background:#c62828"></span>{{ t('legendCompromised') }}
        <span style="background:#90a4ae"></span>{{ t('legendContained') }}
        <span style="background:#fff;border:2px solid #FF4500"></span>{{ t('legendTarget') }}
      </template>
      <template v-else>
        <template v-for="(c, k) in COLORS" :key="k"><span :style="{ background: c }"></span>{{ k }}</template>
      </template>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as d3 from 'd3'
import { t } from '../../i18n'

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  links: { type: Array, default: () => [] },
  compromised: { type: Object, default: () => new Set() },
  contained: { type: Object, default: () => new Set() },
  target: { type: String, default: '' },
  showState: { type: Boolean, default: false },
  hideTypes: { type: Array, default: () => [] },
})
const COLORS = {
  Organization: '#000', Person: '#6a1b9a', Asset: '#1565c0', Service: '#00838f', DataStore: '#ef6c00',
  Account: '#2e7d32', Weakness: '#c62828', Control: '#558b2f', Detection: '#f9a825', ThreatActor: '#4e342e', TrustBoundary: '#9e9e9e',
}
const box = ref(null)
const svg = ref(null)
let sim = null
let nodeSel = null

function draw() {
  const el = svg.value
  if (!el) return
  const w = box.value.clientWidth || 800
  const h = box.value.clientHeight || 520
  const root = d3.select(el)
  root.selectAll('*').remove()
  const keep = props.nodes.filter((n) => !props.hideTypes.includes(n.type))
  const ids = new Set(keep.map((n) => n.id))
  const nodes = keep.map((n) => ({ ...n }))
  const links = props.links.filter((l) => ids.has(l.source) && ids.has(l.target)).map((l) => ({ ...l }))
  const g = root.append('g')
  root.call(d3.zoom().scaleExtent([0.2, 4]).on('zoom', (e) => g.attr('transform', e.transform)))
  const link = g.append('g').attr('stroke', '#bbb').selectAll('line').data(links).join('line').attr('stroke-width', 1)
  nodeSel = g.append('g').selectAll('g').data(nodes).join('g').style('cursor', 'grab')
  nodeSel.append('circle').attr('r', (d) => (d.crown ? 9 : 6))
  nodeSel.append('title').text((d) => `${d.name} (${d.type})`)
  nodeSel.append('text').text((d) => d.name).attr('x', 9).attr('y', 3).attr('font-size', 9).attr('fill', '#333')
  nodeSel.call(d3.drag()
    .on('start', (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y })
    .on('drag', (e, d) => { d.fx = e.x; d.fy = e.y })
    .on('end', (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null }))
  sim = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(links).id((d) => d.id).distance(60))
    .force('charge', d3.forceManyBody().strength(-160))
    .force('center', d3.forceCenter(w / 2, h / 2))
    .force('collide', d3.forceCollide(14))
    .on('tick', () => {
      link.attr('x1', (d) => d.source.x).attr('y1', (d) => d.source.y).attr('x2', (d) => d.target.x).attr('y2', (d) => d.target.y)
      nodeSel.attr('transform', (d) => `translate(${d.x},${d.y})`)
    })
  paint()
}

function paint() {
  if (!nodeSel) return
  nodeSel.select('circle')
    .attr('fill', (d) => {
      if (props.showState) {
        if (props.contained.has(d.id)) return '#90a4ae'
        if (props.compromised.has(d.id)) return '#c62828'
        return '#e0e0e0'
      }
      return COLORS[d.type] || '#777'
    })
    .attr('stroke', (d) => (props.showState && d.id === props.target ? '#FF4500' : d.crown ? '#FF4500' : '#fff'))
    .attr('stroke-width', (d) => (props.showState && d.id === props.target ? 4 : d.crown ? 3 : 1.5))
    .attr('stroke-dasharray', (d) => (d.entry && !props.showState ? '3,2' : null))
}

onMounted(draw)
onBeforeUnmount(() => sim && sim.stop())
watch(() => [props.nodes, props.links, props.hideTypes], draw)
watch(() => [props.compromised, props.contained, props.target], paint)
</script>
