import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, PanResponder, Pressable, StyleSheet, View } from 'react-native';

import { faDigits } from '@/lib/format';
import type { ProductListItem } from '@/lib/types';
import { colors, GUTTER, radius, space } from '@/theme/tokens';
import { Arch } from './Arch';
import { Button, Price, T } from './ui';

/** Mix the categories, so the window does not open on seven pairs of trousers. */
function dress(products: ProductListItem[], max = 7) {
  const seen = new Map<number, number>();
  return products
    .map((p) => {
      const turn = seen.get(p.category.id) ?? 0;
      seen.set(p.category.id, turn + 1);
      return { p, turn };
    })
    .sort((a, b) => a.turn - b.turn)
    .slice(0, max)
    .map((x) => x.p);
}

/**
 * The shop window: the one bold moment of the home page. Clothes that can be
 * tried on stand in lit arches; swipe (or tap a side arch) to bring the next
 * one to the middle, then go straight to the fitting room.
 */
export function Vitrine({ products, width, rounded }: { products: ProductListItem[]; width: number; rounded?: boolean }) {
  const items = useMemo(() => dress(products), [products]);
  // Open in the middle of the row, with a neighbour lit on each side.
  const [start] = useState(() => Math.floor((items.length - 1) / 2));
  const [index, setIndex] = useState(start);
  const pos = useRef(new Animated.Value(start)).current;
  const reduce = useRef(false);

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled()
      .then((r) => {
        reduce.current = r;
      })
      .catch(() => {});
  }, []);

  const archW = Math.min(300, Math.round(width * 0.58));
  const archH = Math.round(archW * 1.42);
  const step = Math.round(archW * 0.94);
  const last = items.length - 1;

  const pan = useMemo(() => {
    const go = (to: number) => {
      const target = Math.max(0, Math.min(last, to));
      setIndex(target);
      if (reduce.current) pos.setValue(target);
      else Animated.spring(pos, { toValue: target, friction: 9, tension: 60, useNativeDriver: true }).start();
    };
    const responder = PanResponder.create({
      onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) > 10 && Math.abs(g.dx) > Math.abs(g.dy),
      // RTL: the next arch waits on the left, so dragging right brings it in.
      onPanResponderMove: (_, g) => pos.setValue(index + g.dx / step),
      onPanResponderRelease: (_, g) => go(g.dx > 40 ? index + 1 : g.dx < -40 ? index - 1 : index),
      onPanResponderTerminate: () => go(index),
    });
    return { go, handlers: responder.panHandlers };
  }, [index, last, pos, step]);

  const current = items[Math.min(index, last)];
  if (!current) return null;

  return (
    <View style={{ width, alignSelf: 'center', borderRadius: rounded ? radius.lg : 0, backgroundColor: colors.ink, paddingVertical: space.xxl, overflow: 'hidden' }}>
      <LinearGradient colors={['#4A3F63', colors.ink]} style={[StyleSheet.absoluteFill, { bottom: '35%' }]} />

      <View style={{ paddingHorizontal: GUTTER, marginBottom: space.xl }}>
        <T variant="title" color="#FFFFFF" center accessibilityRole="header">
          این را روی خودت ببین
        </T>
        <T color="rgba(255,255,255,0.78)" center>
          یک عکس از خودت بده و لباس را بپوش.
        </T>
      </View>

      <View {...pan.handlers} style={{ height: archH }}>
        {items.map((p, i) => {
          const range = [i - 1, i, i + 1];
          return (
            <Animated.View
              key={p.id}
              style={{
                position: 'absolute',
                top: 0,
                left: (width - archW) / 2,
                width: archW,
                height: archH,
                zIndex: i === index ? 2 : 1,
                opacity: pos.interpolate({ inputRange: range, outputRange: [0.45, 1, 0.45], extrapolate: 'clamp' }),
                transform: [
                  { translateX: pos.interpolate({ inputRange: [i - 1, i + 1], outputRange: [-step, step] }) },
                  { translateY: pos.interpolate({ inputRange: range, outputRange: [archH * 0.09, 0, archH * 0.09], extrapolate: 'clamp' }) },
                  { scale: pos.interpolate({ inputRange: range, outputRange: [0.82, 1, 0.82], extrapolate: 'clamp' }) },
                ],
              }}
            >
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={i === index ? `${p.name}، دیدن لباس` : `نمایش ${p.name}`}
                onPress={() => (i === index ? router.push(`/product/${p.slug}`) : pan.go(i))}
              >
                <Arch width={archW} height={archH} background={colors.inkSoft}>
                  {p.image ? <Image source={{ uri: p.image }} style={{ width: archW, height: archH }} contentFit="cover" transition={250} /> : null}
                </Arch>
              </Pressable>
            </Animated.View>
          );
        })}
      </View>

      <View style={{ paddingHorizontal: GUTTER, marginTop: space.xl, alignItems: 'center', gap: space.xs }} accessibilityLiveRegion="polite">
        <T variant="section" color="#FFFFFF" center numberOfLines={1}>
          {current.name}
        </T>
        <Price price={current.price} compareAt={current.compare_at_price} color="#FFFFFF" />
        <Button
          label="پرو کن"
          icon="arch"
          size="lg"
          style={{ width: archW, marginTop: space.md }}
          accessibilityHint={`لباس ${faDigits(index + 1)} از ${faDigits(items.length)}`}
          onPress={() => router.push({ pathname: '/tryon/[slug]', params: { slug: current.slug } })}
        />
      </View>
    </View>
  );
}
