import { Image, type ImageLoadEventData } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AccessibilityInfo, FlatList, PanResponder, Pressable, ScrollView, View } from 'react-native';

import { faDigits } from '@/lib/format';
import { useGrid } from '@/lib/layout';
import { openLink } from '@/lib/links';
import type { Banner, ProductListItem, Shortcut } from '@/lib/types';
import { colors, GUTTER, radius, space } from '@/theme/tokens';
import { ProductCard } from './ProductCard';
import { T } from './ui';

const SIDE_BY_SIDE_FROM = 800;

/**
 * Slider of up to a few banners: one slide at a time, advances by itself every
 * few seconds, swipe or tap the dots to change. (One slide in view instead of a
 * scrolled strip keeps it identical on Android, iOS and the web in RTL.)
 * The frame follows the first image's own shape (wide or tall), so artwork is
 * never cropped through its text; `ratio` is the height/width used until it loads.
 */
export function BannerCarousel({
  banners,
  width,
  interval = 4500,
  height: fixedHeight,
  ratio = 0.5,
}: {
  banners: Banner[];
  width: number;
  interval?: number;
  height?: number;
  ratio?: number;
}) {
  const [page, setPage] = useState(0);
  const [reduceMotion, setReduceMotion] = useState(false);
  const [artRatio, setArtRatio] = useState<number | null>(null);
  const paused = useRef(false);
  // With room for all of them, slides stand side by side: posters keep their shape and nothing has to rotate.
  const sideBySide = width >= SIDE_BY_SIDE_FROM && banners.length > 1;
  const shown = sideBySide ? Math.min(banners.length, 3) : 1;
  const itemW = Math.floor((Math.min(width, sideBySide ? width : SIDE_BY_SIDE_FROM) - GUTTER * 2 - space.md * (shown - 1)) / shown);
  const height = fixedHeight ?? Math.round(itemW * (artRatio ?? ratio));
  const count = banners.length;

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setReduceMotion).catch(() => {});
  }, []);

  // Have the other slides ready, so the crossfade never shows an empty frame.
  const urls = banners.map((b) => b.image).join('|');
  useEffect(() => {
    if (urls) Image.prefetch(urls.split('|')).catch(() => {});
  }, [urls]);

  const measure = (e: ImageLoadEventData) => {
    const { width: w, height: h } = e.source;
    if (w > 0) setArtRatio(Math.max(0.4, Math.min(1.3, h / w)));
  };

  const go = useCallback((next: number) => setPage((next + count) % count), [count]);

  useEffect(() => {
    if (count < 2 || reduceMotion || sideBySide) return;
    const id = setInterval(() => {
      if (!paused.current) go(page + 1);
    }, interval);
    return () => clearInterval(id);
  }, [count, go, interval, page, reduceMotion, sideBySide]);

  // Swipe: in RTL, swiping toward the right shows the next slide.
  const pan = useMemo(
    () =>
      PanResponder.create({
        onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy),
        onPanResponderGrant: () => {
          paused.current = true;
        },
        onPanResponderRelease: (_, g) => {
          paused.current = false;
          if (g.dx > 40) go(page + 1);
          else if (g.dx < -40) go(page - 1);
        },
        onPanResponderTerminate: () => {
          paused.current = false;
        },
      }),
    [go, page],
  );

  if (!count) return null;
  if (sideBySide) {
    return (
      <View style={{ flexDirection: 'row', gap: space.md, paddingHorizontal: GUTTER }}>
        {banners.slice(0, shown).map((b, i) => (
          <Pressable
            key={b.id}
            accessibilityRole={b.link.type === 'none' ? 'image' : 'link'}
            accessibilityLabel={b.title}
            onPress={() => openLink(b.link)}
            style={{ width: itemW, height, borderRadius: radius.lg, overflow: 'hidden', backgroundColor: colors.line }}
          >
            <Image source={{ uri: b.image }} style={{ width: itemW, height }} contentFit="cover" transition={200} onLoad={i === 0 ? measure : undefined} />
          </Pressable>
        ))}
      </View>
    );
  }
  const index = Math.min(page, count - 1);
  const item = banners[index];
  return (
    <View style={{ gap: space.md, paddingHorizontal: GUTTER }}>
      <View {...pan.panHandlers}>
        <Pressable
          accessibilityRole={item.link.type === 'none' ? 'image' : 'link'}
          accessibilityLabel={item.title}
          accessibilityHint={count > 1 ? `اسلاید ${faDigits(index + 1)} از ${faDigits(count)}` : undefined}
          onPress={() => openLink(item.link)}
          style={{ width: itemW, height, borderRadius: radius.lg, overflow: 'hidden', backgroundColor: colors.line }}
        >
          <Image
            source={{ uri: item.image }}
            style={{ width: itemW, height }}
            contentFit="cover"
            transition={reduceMotion ? 0 : 600}
            onLoad={index === 0 ? measure : undefined}
          />
        </Pressable>
      </View>
      {count > 1 && (
        <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 6 }}>
          {banners.map((b, i) => (
            <Pressable
              key={b.id}
              accessibilityRole="button"
              accessibilityLabel={`اسلاید ${faDigits(i + 1)}`}
              accessibilityState={{ selected: i === index }}
              hitSlop={8}
              onPress={() => go(i)}
              style={{ width: i === index ? 22 : 6, height: 6, borderRadius: 3, backgroundColor: i === index ? colors.ink : colors.faint }}
            />
          ))}
        </View>
      )}
    </View>
  );
}

interface TileCategory {
  id: number;
  name: string;
  slug: string;
  image: string | null;
}

function CategoryTile({ category: c, width, height, large }: { category: TileCategory; width: number; height: number; large?: boolean }) {
  return (
    <Pressable
      accessibilityRole="link"
      accessibilityLabel={c.name}
      onPress={() => router.push({ pathname: '/category/[slug]', params: { slug: c.slug } })}
      style={({ pressed }) => ({ width, height, borderRadius: radius.md, overflow: 'hidden', backgroundColor: colors.inkSoft, opacity: pressed ? 0.85 : 1 })}
    >
      {c.image && <Image source={{ uri: c.image }} style={{ width, height }} contentFit="cover" contentPosition="top" transition={200} />}
      <LinearGradient colors={['rgba(28,26,43,0)', 'rgba(28,26,43,0.82)']} style={{ position: 'absolute', start: 0, end: 0, bottom: 0, height: '60%' }} />
      <View style={{ position: 'absolute', start: space.md, end: space.md, bottom: space.sm }}>
        <T variant={large ? 'title' : 'section'} color="#FFFFFF" numberOfLines={2} style={large ? undefined : { fontSize: width < 130 ? 17 : 21, lineHeight: width < 130 ? 25 : 30 }}>
          {c.name}
        </T>
      </View>
    </Pressable>
  );
}

/** Rows of the category mosaic: one wide lead tile, then pairs, closing with a row of three. */
function mosaicRows(n: number): number[] {
  const rows: number[] = [];
  let left = n;
  if (n % 2 === 1 || n >= 6) {
    rows.push(1);
    left -= 1;
  }
  while (left > 3) {
    rows.push(2);
    left -= 2;
  }
  if (left > 0) rows.push(left);
  return rows;
}

/** Photo tiles for clothing categories (home, `mosaic`) and subcategories (category page). */
export function CategoryTiles({ categories, width, mosaic }: { categories: TileCategory[]; width: number; mosaic?: boolean }) {
  const inner = width - GUTTER * 2;
  if (width >= SIDE_BY_SIDE_FROM) {
    // Laptop: equal tiles in one row (wrapping after six)
    const perRow = Math.min(6, Math.max(4, categories.length));
    const w = Math.floor((inner - space.md * (perRow - 1)) / perRow);
    return (
      <View style={{ paddingHorizontal: GUTTER, flexDirection: 'row', flexWrap: 'wrap', gap: space.md }}>
        {categories.map((c) => (
          <CategoryTile key={c.id} category={c} width={w} height={Math.round(w * 1.3)} />
        ))}
      </View>
    );
  }
  const rows = mosaic ? mosaicRows(categories.length) : Array.from({ length: Math.ceil(categories.length / 2) }, () => 2);
  let at = 0;
  return (
    <View style={{ paddingHorizontal: GUTTER, gap: space.sm }}>
      {rows.map((n, r) => {
        const items = categories.slice(at, (at += n));
        const w = Math.floor((inner - space.sm * (n - 1)) / n);
        const h = Math.round(n === 1 ? w * 0.72 : n === 2 ? w * 1.2 : w * 1.35);
        return (
          <View key={r} style={{ flexDirection: 'row', gap: space.sm }}>
            {items.map((c) => (
              <CategoryTile key={c.id} category={c} width={w} height={h} large={n === 1} />
            ))}
          </View>
        );
      })}
    </View>
  );
}

/** The employer's promotional icons: round tiles that jump to a category, product or link. */
export function ShortcutRow({ shortcuts }: { shortcuts: Shortcut[] }) {
  if (!shortcuts.length) return null;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ paddingHorizontal: GUTTER, gap: space.lg }}>
      {shortcuts.map((s) => (
        <Pressable
          key={s.id}
          accessibilityRole="link"
          accessibilityLabel={s.title}
          onPress={() => openLink(s.link)}
          style={{ width: 68, alignItems: 'center', gap: space.xs }}
        >
          <View
            style={{
              width: 64,
              height: 64,
              borderRadius: 32,
              backgroundColor: colors.surface,
              borderWidth: 1,
              borderColor: colors.line,
              alignItems: 'center',
              justifyContent: 'center',
              overflow: 'hidden',
            }}
          >
            <Image source={{ uri: s.icon }} style={{ width: 40, height: 40 }} contentFit="contain" />
          </View>
          <T variant="tiny" center numberOfLines={1} color={colors.inkSoft}>
            {s.title}
          </T>
        </Pressable>
      ))}
    </ScrollView>
  );
}

export function ProductRail({ products, cardWidth = 148 }: { products: ProductListItem[]; cardWidth?: number }) {
  return (
    <FlatList
      horizontal
      data={products}
      keyExtractor={(p) => String(p.id)}
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={{ paddingHorizontal: GUTTER, gap: space.md }}
      renderItem={({ item }) => <ProductCard product={item} width={cardWidth} />}
    />
  );
}

export function ProductGrid({ products, onPick }: { products: ProductListItem[]; onPick?: (slug: string) => void }) {
  const { cardWidth } = useGrid();
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', paddingHorizontal: GUTTER, columnGap: space.md, rowGap: space.xl }}>
      {products.map((p) => (
        <ProductCard key={p.id} product={p} width={cardWidth} onPress={onPick && (() => onPick(p.slug))} />
      ))}
    </View>
  );
}
