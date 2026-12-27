import type { ReactNode } from 'react';
import { View } from 'react-native';

import { FRAME_WIDTH, useDesktopFrame } from '@/lib/layout';
import { colors, space } from '@/theme/tokens';
import { T } from './ui';

/** On a wide browser window, centre the phone-width app on the brand red (an entry surface). */
export function DesktopFrame({ children }: { children: ReactNode }) {
  const { framed, roomy } = useDesktopFrame();
  // Same tree in both cases, so resizing the window never remounts the app.
  return (
    <View style={{ flex: 1, flexDirection: 'row', justifyContent: 'center', gap: 88, backgroundColor: framed ? colors.anar : colors.porcelain }}>
      {framed && roomy ? (
        <View style={{ width: 380, justifyContent: 'center', gap: space.md }}>
          <T variant="hero" color="#FFFFFF" style={{ fontSize: 92, lineHeight: 124 }}>
            سرخیابون
          </T>
          <T color="rgba(255,255,255,0.88)" style={{ fontSize: 20, lineHeight: 36 }}>
            لباس را روی عکس خودت ببین، بعد بخر.
          </T>
        </View>
      ) : null}
      <View key="app" style={framed ? { width: FRAME_WIDTH, overflow: 'hidden' } : { flex: 1 }}>
        {children}
      </View>
    </View>
  );
}
