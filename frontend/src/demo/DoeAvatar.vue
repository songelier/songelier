<script setup lang="ts">
// A stylized portrait of one of the demo's family, drawn in shades of the Member
// colour around it (--member), so it follows the card's colour, light or dark.
import type { Doe } from './family'

defineProps<{ who: Doe }>()
</script>

<template>
  <svg viewBox="0 0 120 120" class="block rounded-full" aria-hidden="true">
    <rect width="120" height="120" class="soft" />

    <template v-if="who === 'john'">
      <!-- Shoulders in a shirt, a collar, short hair and glasses. -->
      <path d="M18 120 C18 92 36 80 60 80 C84 80 102 92 102 120 Z" class="full" />
      <path d="M50 80 L60 94 L70 80 Z" class="light" />
      <rect x="52" y="64" width="16" height="18" rx="6" class="skin" />
      <circle cx="60" cy="50" r="22" class="skin" />
      <path
        d="M37 50 C36 32 47 25 60 25 C74 25 85 32 83 50 C80 41 72 36 60 37 C49 37 41 42 37 50 Z"
        class="deep"
      />
      <g class="frame">
        <circle cx="51" cy="52" r="6.5" />
        <circle cx="69" cy="52" r="6.5" />
        <path d="M57.5 52 H62.5" />
      </g>
      <circle cx="51" cy="52" r="1.8" class="deep" />
      <circle cx="69" cy="52" r="1.8" class="deep" />
      <path d="M53 63 Q60 68 67 63" class="line" />
    </template>

    <template v-else-if="who === 'jane'">
      <!-- Long hair, and headphones over it. -->
      <path
        d="M35 58 C32 30 47 22 60 22 C74 22 88 30 85 58 L88 88 C80 92 72 88 70 82 L50 82 C48 88 40 92 32 88 Z"
        class="deep"
      />
      <path d="M20 120 C20 94 38 82 60 82 C82 82 100 94 100 120 Z" class="full" />
      <rect x="52" y="64" width="16" height="20" rx="6" class="skin" />
      <circle cx="60" cy="51" r="21" class="skin" />
      <path
        d="M39 48 C40 34 50 29 61 29 C72 29 80 35 81 47 C74 42 66 38 56 40 C49 41 43 44 39 48 Z"
        class="deep"
      />
      <path d="M34 54 C34 22 86 22 86 54" class="band" />
      <rect x="28" y="44" width="12" height="20" rx="6" class="full" />
      <rect x="80" y="44" width="12" height="20" rx="6" class="full" />
      <circle cx="52" cy="53" r="2.2" class="deep" />
      <circle cx="68" cy="53" r="2.2" class="deep" />
      <path d="M54 62 Q60 67 66 62" class="line" />
    </template>

    <template v-else>
      <!-- Small, with two bunches of hair and round cheeks. -->
      <path d="M30 120 C30 100 43 90 60 90 C77 90 90 100 90 120 Z" class="full" />
      <circle cx="37" cy="48" r="10" class="deep" />
      <circle cx="83" cy="48" r="10" class="deep" />
      <rect x="53" y="74" width="14" height="18" rx="6" class="skin" />
      <circle cx="60" cy="58" r="22" class="skin" />
      <path
        d="M39 54 C39 40 48 35 60 35 C72 35 81 40 81 54 C76 47 69 45 63 46 L60 41 L56 46 C50 46 43 48 39 54 Z"
        class="deep"
      />
      <circle cx="51" cy="60" r="2.4" class="deep" />
      <circle cx="69" cy="60" r="2.4" class="deep" />
      <circle cx="46" cy="67" r="4" class="cheek" />
      <circle cx="74" cy="67" r="4" class="cheek" />
      <path d="M54 68 Q60 74 66 68" class="line" />
    </template>
  </svg>
</template>

<style scoped>
/* Faces stay light in both themes, so the eyes and smile show. */
svg {
  --skin: color-mix(in oklab, var(--member) 28%, var(--panel));
  --cheek: color-mix(in oklab, var(--member) 45%, var(--panel));
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme='light']) svg {
    --skin: color-mix(in oklab, var(--member) 30%, var(--ink));
    --cheek: color-mix(in oklab, var(--member) 60%, var(--ink));
  }
}
:root[data-theme='dark'] svg {
  --skin: color-mix(in oklab, var(--member) 30%, var(--ink));
  --cheek: color-mix(in oklab, var(--member) 60%, var(--ink));
}
.soft {
  fill: color-mix(in oklab, var(--member) 14%, var(--panel));
}
.skin {
  fill: var(--skin);
}
.cheek {
  fill: var(--cheek);
}
.full {
  fill: var(--member);
}
.deep {
  fill: color-mix(in oklab, var(--member) 70%, black);
}
.light {
  fill: var(--panel);
}
.line,
.frame {
  fill: none;
  stroke: color-mix(in oklab, var(--member) 70%, black);
  stroke-width: 2.5;
  stroke-linecap: round;
}
.band {
  fill: none;
  stroke: var(--member);
  stroke-width: 5;
  stroke-linecap: round;
}
</style>
