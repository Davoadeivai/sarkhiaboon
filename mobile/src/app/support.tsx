import { Linking, Pressable, View } from 'react-native';

import { Icon, type IconName } from '@/components/Icon';
import { Page, ScreenHeader } from '@/components/Screen';
import { Card, EmptyState, ErrorState, Loading, T } from '@/components/ui';
import { faDigits, ltr } from '@/lib/format';
import { useStoreInfo } from '@/lib/queries';
import { narrowScreen } from '@/lib/layout';
import { colors, space } from '@/theme/tokens';

function ContactRow({ icon, label, value, url }: { icon: IconName; label: string; value?: string; url?: string }) {
  return (
    <Pressable
      accessibilityRole={url ? 'link' : 'text'}
      disabled={!url}
      onPress={() => url && Linking.openURL(url).catch(() => {})}
      style={{ flexDirection: 'row', alignItems: 'center', gap: space.md, minHeight: 48 }}
    >
      <Icon name={icon} size={22} color={url ? colors.firouzeh : colors.mute} />
      <View style={{ flex: 1 }}>
        <T variant={value ? 'small' : 'bodyStrong'} color={value ? colors.mute : colors.ink}>
          {label}
        </T>
        {!!value && <T variant="bodyStrong">{value}</T>}
      </View>
      {!!url && <Icon name="forward" size={18} color={colors.faint} />}
    </Pressable>
  );
}

function Section({ title, body }: { title: string; body: string }) {
  if (!body.trim()) return null;
  return (
    <View style={{ gap: space.sm }}>
      <T variant="heading" accessibilityRole="header">
        {title}
      </T>
      <T color={colors.inkSoft}>{body.trim()}</T>
    </View>
  );
}

/** Support contacts and store policies. Everything here comes from the admin panel; empty parts stay hidden. */
export default function SupportScreen() {
  const { data, isLoading, error, refetch } = useStoreInfo();

  const hasContact = !!data && !!(data.support_phone || data.support_link || data.address || data.enamad_link);
  const hasText = !!data && !!(data.about || data.terms || data.return_policy).trim();

  return (
    <View style={narrowScreen}>
      <ScreenHeader title="پشتیبانی و قوانین" />
      {isLoading ? (
        <Loading />
      ) : !data ? (
        <ErrorState message={error?.message ?? 'اطلاعات پشتیبانی دریافت نشد.'} onRetry={() => refetch()} />
      ) : !hasContact && !hasText ? (
        <EmptyState icon="box" title="هنوز چیزی ثبت نشده" body="راه‌های تماس و قوانین خرید به‌زودی اینجا می‌آید." />
      ) : (
        <Page contentStyle={{ gap: space.xl }}>
          {hasContact && (
            <Card style={{ gap: space.sm }}>
              {!!data.support_phone && (
                <ContactRow
                  icon="user"
                  label={data.support_hours ? `تلفن پشتیبانی، ${data.support_hours}` : 'تلفن پشتیبانی'}
                  value={ltr(faDigits(data.support_phone))}
                  url={`tel:${data.support_phone.replace(/[^\d+]/g, '')}`}
                />
              )}
              {!!data.support_link && <ContactRow icon="share" label="گفت‌وگو با پشتیبانی" url={data.support_link} />}
              {!!data.address && <ContactRow icon="pin" label="نشانی" value={data.address} />}
              {!!data.enamad_link && <ContactRow icon="lock" label="نماد اعتماد الکترونیکی" url={data.enamad_link} />}
            </Card>
          )}
          <Section title="درباره‌ی ما" body={data.about} />
          <Section title="قوانین خرید" body={data.terms} />
          <Section title="شرایط بازگشت کالا" body={data.return_policy} />
        </Page>
      )}
    </View>
  );
}
