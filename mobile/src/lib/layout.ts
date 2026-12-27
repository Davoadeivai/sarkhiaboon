import { Platform, useWindowDimensions } from 'react-native';

/** The app is drawn for phones; on a wide browser window it sits in a phone-width frame. */
export const FRAME_WIDTH = 460;
const FRAME_FROM = 620;

/** Width available to a screen. Use this instead of useWindowDimensions(). */
export function useScreenWidth() {
  const { width } = useWindowDimensions();
  return Platform.OS === 'web' && width >= FRAME_FROM ? FRAME_WIDTH : width;
}

/** Whether the desktop frame is shown, and whether there is room for text beside it. */
export function useDesktopFrame() {
  const { width } = useWindowDimensions();
  return { framed: Platform.OS === 'web' && width >= FRAME_FROM, roomy: width >= 1080 };
}
