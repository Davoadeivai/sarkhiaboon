import { router, usePathname } from 'expo-router';
import type { ReactNode } from 'react';
import { Pressable, View } from 'react-native';

import { faDigits } from '@/lib/format';
import { useScreenWidth, useWide } from '@/lib/layout';
import { useCart } from '@/lib/queries';
import { colors, space } from '@/theme/tokens';
import { Arch } from './Arch';
import { IconButton, T } from './ui';

const LINKS = [
  { href: '/', label: 'ویترین' },
  { href: '/catalog', label: 'دسته‌ها' },
  { href: '/closet', label: 'کمد' },
] as const;

/** Laptop navigation; it takes the place of the phone's bottom tabs. */
function TopBar({ path }: { path: string }) {
  const width = useScreenWidth();
  const { data: cart } = useCart();
  const count = cart?.items.reduce((n, i) => n + i.quantity, 0) ?? 0;

  return (
    <View style={{ backgroundColor: colors.surface, borderBottomWidth: 1, borderBottomColor: colors.line }}>
      <View style={{ width, alignSelf: 'center', height: 76, flexDirection: 'row', alignItems: 'center', gap: space.xxl }}>
        <Pressable accessibilityRole="link" accessibilityLabel="سرخیابون، ویترین" onPress={() => router.navigate('/')} style={{ flexDirection: 'row', alignItems: 'center', gap: space.sm }}>
          <Arch width={16} height={30} bottomRadius={0} background={colors.anar} />
          <T variant="title">سرخیابون</T>
        </Pressable>

        <View role="navigation" style={{ flex: 1, flexDirection: 'row', alignSelf: 'stretch', gap: space.xl }}>
          {LINKS.map((l) => {
            const active = path === l.href;
            return (
              <Pressable
                key={l.href}
                accessibilityRole="link"
                accessibilityState={{ selected: active }}
                onPress={() => router.navigate(l.href)}
                style={{ justifyContent: 'center', paddingHorizontal: space.xs, borderBottomWidth: 3, borderBottomColor: active ? colors.firouzeh : 'transparent' }}
              >
                <T variant="bodyStrong" color={active ? colors.ink : colors.mute}>
                  {l.label}
                </T>
              </Pressable>
            );
          })}
        </View>

        <View style={{ flexDirection: 'row', gap: space.sm }}>
          <IconButton name="search" label="جست‌وجو" onPress={() => router.navigate({ pathname: '/catalog', params: { focus: '1' } })} />
          <IconButton name="heart" label="علاقه‌مندی‌ها" onPress={() => router.navigate('/favorites')} />
          <View>
            <IconButton name="bag" label={count ? `سبد خرید، ${faDigits(count)} کالا` : 'سبد خرید'} onPress={() => router.navigate('/cart')} />
            {count > 0 && (
              <View pointerEvents="none" style={{ position: 'absolute', top: -4, end: -4, minWidth: 20, height: 20, borderRadius: 10, paddingHorizontal: 5, backgroundColor: colors.firouzeh, alignItems: 'center', justifyContent: 'center' }}>
                <T variant="tiny" color="#FFFFFF">
                  {faDigits(count)}
                </T>
              </View>
            )}
          </View>
          <IconButton name="user" label="حساب من" onPress={() => router.navigate('/profile')} />
        </View>
      </View>
    </View>
  );
}

/** On a laptop: top bar, then the screens centred in a wide column. On a phone the screens fill the window. */
export function WebShell({ children }: { children: ReactNode }) {
  const wide = useWide();
  const width = useScreenWidth();
  const path = usePathname();
  // The red entry screen stays edge to edge, with nothing around it.
  const framed = wide && path !== '/login';
  // Same tree in every case, so resizing the window never remounts the screens.
  return (
    <View style={{ flex: 1, backgroundColor: colors.porcelain }}>
      {framed ? <TopBar path={path} /> : null}
      <View key="screens" style={framed ? { flex: 1, width, alignSelf: 'center' } : { flex: 1 }}>
        {children}
      </View>
    </View>
  );
}
