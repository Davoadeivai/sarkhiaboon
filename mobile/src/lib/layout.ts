import { Platform, useWindowDimensions, type ViewStyle } from 'react-native';

import { colors, GUTTER, space } from '@/theme/tokens';

/** From this window width the web app uses the laptop layout: top bar, side-by-side sections, more columns. */
const WIDE_FROM = 900;
const MAX_CONTENT = 1760;
const SIDE_MARGIN = 40;

/** Reading width for forms, carts and texts, which get worse when stretched across a laptop. */
export const NARROW_WIDTH = 760;

/** Root style for those screens. Phones are narrower than this, so nothing changes there. */
export const narrowScreen: ViewStyle = {
  flex: 1,
  width: '100%',
  maxWidth: NARROW_WIDTH,
  alignSelf: 'center',
  backgroundColor: colors.porcelain,
};

export function useWide() {
  const { width } = useWindowDimensions();
  return Platform.OS === 'web' && width >= WIDE_FROM;
}

/** Width available to a screen. Use this instead of useWindowDimensions(). */
export function useScreenWidth() {
  const { width } = useWindowDimensions();
  const wide = useWide();
  return wide ? Math.min(width - SIDE_MARGIN * 2, MAX_CONTENT) : width;
}

/** Product grid: 2 columns on phones, up to 5 on a laptop. */
export function useGrid() {
  const width = useScreenWidth();
  const columns = width >= 1200 ? 5 : width >= 820 ? 4 : width >= 600 ? 3 : 2;
  const cardWidth = Math.floor((width - GUTTER * 2 - space.md * (columns - 1)) / columns);
  return { columns, cardWidth };
}
