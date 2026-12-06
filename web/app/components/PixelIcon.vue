<script setup lang="ts">
// Íconos pixel 8×8 para las funciones de un mazo.
const props = defineProps<{ name: string, size?: number, color?: string }>()
const ICONS: Record<string, string[]> = {
  ramp: ['...##...', '..####..', '.######.', '...##...', '...##...', '..####..', '.##..##.', '##....##'],
  robo: ['.######.', '.#....#.', '.#.##.#.', '.#....#.', '.#.##.#.', '.#....#.', '.######.', '........'],
  removal: ['...##...', '...##...', '........', '##.##.##', '##.##.##', '........', '...##...', '...##...'],
  wipes: ['#..##..#', '.#.##.#.', '..####..', '########', '########', '..####..', '.#.##.#.', '#..##..#'],
  proteccion: ['########', '#......#', '#.####.#', '#.####.#', '#.####.#', '.#.##.#.', '..#..#..', '...##...'],
  tutores: ['.####...', '#....#..', '#....#..', '#....#..', '.####...', '....##..', '.....##.', '......##'],
  counters: ['..####..', '.#....#.', '#....#.#', '#...#..#', '#..#...#', '#.#....#', '.#....#.', '..####..'],
}
const rects = computed(() => {
  const out: { x: number, y: number }[] = []
  ;(ICONS[props.name] ?? []).forEach((r, y) => r.split('').forEach((ch, x) => { if (ch === '#') out.push({ x, y }) }))
  return out
})
</script>

<template>
  <svg :width="size ?? 20" :height="size ?? 20" viewBox="0 0 8 8" :fill="color ?? 'currentColor'" shape-rendering="crispEdges" aria-hidden="true">
    <rect v-for="p in rects" :key="p.x + '-' + p.y" :x="p.x" :y="p.y" width="1" height="1" />
  </svg>
</template>
