import { Image } from 'expo-image';
import * as Haptics from 'expo-haptics';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef } from 'react';
import { Platform, Pressable, ScrollView, View } from 'react-native';

import { Mirror } from '@/components/Arch';
import { BannerCarousel } from '@/components/home';
import { Icon } from '@/components/Icon';
import { BottomBar, ScreenHeader } from '@/components/Screen';
import { Button, ErrorState, Loading, Notice, Price, T } from '@/components/ui';
import { NARROW_WIDTH, narrowScreen, useScreenWidth } from '@/lib/layout';
import { faDigits, faOrdinal } from '@/lib/format';
import { DEMO } from '@/lib/demo/runtime';
import { useBanners, useJob, useSaveJob } from '@/lib/queries';
import type { TryOnJob } from '@/lib/types';
import { colors, GUTTER, radius, space } from '@/theme/tokens';

function statusText(job: TryOnJob): { title: string; body: string } {
  if (job.status === 'queued') {
    const pos = job.queue_position ?? 1;
    return pos > 1
      ? { title: `نفر ${faOrdinal(pos)} در صف هستی`, body: 'به‌زودی نوبتت می‌رسد. می‌توانی همین‌جا منتظر بمانی.' }
      : { title: 'نوبت توست', body: 'پردازش تصویر همین الان شروع می‌شود.' };
  }
  return { title: 'در حال ساخت تصویر پرو', body: 'معمولاً کمتر از یک دقیقه طول می‌کشد.' };
}

export default function TryOnJobScreen() {
  const { id, preview } = useLocalSearchParams<{ id: string; preview?: string }>();
  const width = Math.min(useScreenWidth(), NARROW_WIDTH);
  const job = useJob(id);
  const save = useSaveJob();
  const ads = useBanners('tryon_wait').data ?? [];
  const announced = useRef(false);

  const j = job.data;
  const mirrorW = Math.min(width - GUTTER * 2, 380);

  useEffect(() => {
    if (j?.status === 'completed' && !announced.current) {
      announced.current = true;
      if (Platform.OS !== 'web') Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success).catch(() => {});
    }
  }, [j?.status]);

  if (job.isLoading) return <Loading />;
  if (job.error || !j)
    return (
      <View style={{ flex: 1 }}>
        <ScreenHeader title="پرو مجازی" />
        <ErrorState message={job.error?.message ?? 'این پرو پیدا نشد.'} onRetry={() => job.refetch()} />
      </View>
    );

  const running = j.status === 'queued' || j.status === 'processing';
  const done = j.status === 'completed';
  const failed = j.status === 'failed';

  return (
    <View style={narrowScreen}>
      <ScreenHeader title={done ? 'نتیجه‌ی پرو' : 'پرو مجازی'} onBack={() => (router.canGoBack() ? router.back() : router.replace('/'))} />
      <ScrollView contentContainerStyle={{ paddingHorizontal: GUTTER, paddingBottom: space.xxl, gap: space.xl, alignItems: 'center' }}>
        <View accessibilityLiveRegion="polite" style={{ alignItems: 'center', gap: space.lg }}>
          <Mirror
            width={mirrorW}
            uri={done ? j.result_image : preview || j.product.image}
            scanning={running}
            dim={!done}
            label={done ? `تصویر پرو ${j.product.name}` : undefined}
          >
            {failed && (
              <View style={{ position: 'absolute', top: 0, bottom: 0, left: 0, right: 0, alignItems: 'center', justifyContent: 'center' }}>
                <Icon name="close" size={40} color="#FFFFFF" />
              </View>
            )}
          </Mirror>

          {running && (
            <View style={{ alignItems: 'center', gap: 2 }}>
              <T variant="heading" center>
                {statusText(j).title}
              </T>
              <T color={colors.mute} center>
                {statusText(j).body}
              </T>
            </View>
          )}
        </View>

        {running && ads.length > 0 && (
          <View style={{ alignSelf: 'stretch', marginHorizontal: -GUTTER, gap: space.sm }}>
            <BannerCarousel banners={ads.slice(0, 3)} width={width} interval={3500} />
          </View>
        )}

        <View style={{ alignItems: 'center', alignSelf: 'stretch' }}>

          {done && (
            <T variant="small" color={colors.mute} center>
              {j.from_cache
                ? 'این ترکیب را قبلاً ساخته بودی؛ از سهمیه‌ات کم نشد.'
                : j.generation_seconds && j.generation_seconds >= 1
                  ? `ساخته‌شده در ${faDigits(Math.round(j.generation_seconds))} ثانیه`
                  : ''}
            </T>
          )}
        </View>

        {done && DEMO && (
          <View style={{ alignSelf: 'stretch' }}>
            <Notice tone="warn" text="در نسخه‌ی نمایشی، طرح لباس فقط روی عکست گذاشته می‌شود. در اپ واقعی، هوش مصنوعی لباس را با فرم بدن، نور و چین پارچه روی تنت می‌سازد." />
          </View>
        )}

        {failed && (
          <View style={{ alignSelf: 'stretch', gap: space.md }}>
            <Notice tone="error" text={j.error_message || 'ساخت تصویر انجام نشد. با یک عکس دیگر دوباره امتحان کن.'} />
            <T variant="small" color={colors.mute}>
              پروهای ناموفق از سهمیه‌ی روزانه‌ات کم نمی‌شوند.
            </T>
          </View>
        )}

        <Pressable
          accessibilityRole="link"
          accessibilityLabel={`دیدن ${j.product.name}`}
          onPress={() => router.push(`/product/${j.product.slug}`)}
          style={{
            alignSelf: 'stretch',
            flexDirection: 'row',
            alignItems: 'center',
            gap: space.md,
            backgroundColor: colors.surface,
            borderRadius: radius.lg,
            borderWidth: 1,
            borderColor: colors.line,
            padding: space.md,
          }}
        >
          <View style={{ width: 52, height: 64, borderRadius: radius.sm, overflow: 'hidden', backgroundColor: colors.porcelain }}>
            {j.product.image && <Image source={{ uri: j.product.image }} style={{ width: 52, height: 64 }} contentFit="cover" />}
          </View>
          <View style={{ flex: 1, gap: 2 }}>
            <T variant="bodyStrong" numberOfLines={1}>
              {j.product.name}
            </T>
            <Price price={j.product.price} />
          </View>
          <Icon name="forward" size={20} color={colors.mute} />
        </Pressable>

        {done && (
          <View style={{ alignSelf: 'stretch', gap: space.sm }}>
            <Button
              label={j.is_saved ? 'در کمد من ذخیره شد' : 'ذخیره در کمد من'}
              icon={j.is_saved ? 'check' : 'closet'}
              tone="outline"
              loading={save.isPending}
              onPress={() => save.mutate({ id: j.id, save: !j.is_saved })}
            />
            <View style={{ flexDirection: 'row', gap: space.sm, alignItems: 'flex-start' }}>
              <Icon name="lock" size={16} color={colors.mute} />
              <T variant="small" color={colors.mute} style={{ flex: 1 }}>
                این تصویر فقط داخل سرخیابون و در حساب خودت نگه داشته می‌شود و روی گالری گوشی ذخیره نمی‌شود.
              </T>
            </View>
          </View>
        )}
      </ScrollView>

      {(done || failed) && (
        <BottomBar>
          {done ? (
            <>
              <Button label="خریدش کن" icon="bag" size="lg" style={{ flex: 1 }} onPress={() => router.push(`/product/${j.product.slug}`)} />
              <Button label="لباس دیگر" tone="outline" size="lg" style={{ flex: 1 }} onPress={() => router.push({ pathname: '/catalog', params: { tryon: '1' } })} />
            </>
          ) : (
            <Button
              label="با عکس دیگر امتحان کن"
              icon="refresh"
              size="lg"
              style={{ flex: 1 }}
              onPress={() => router.replace({ pathname: '/tryon/[slug]', params: { slug: j.product.slug } })}
            />
          )}
        </BottomBar>
      )}
    </View>
  );
}
