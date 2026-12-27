import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Page, ScreenHeader } from '@/components/Screen';
import { Button, Card, Notice, T } from '@/components/ui';
import { startGuestSession } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { clearCatalogCache } from '@/lib/offline';
import { deleteAccount } from '@/lib/queries';
import { narrowScreen } from '@/lib/layout';
import { colors, space } from '@/theme/tokens';

const REMOVED = ['نام و شماره موبایلت', 'عکس‌ها، نتیجه‌های پرو و کمدت', 'نشانی‌ها، سبد خرید و علاقه‌مندی‌ها', 'سفارش‌هایی که پرداخت نکرده‌ای'];

/** A full screen, not a popup: the customer reads what is lost before pressing the final button. */
export default function DeleteAccountScreen() {
  const qc = useQueryClient();
  const clear = useAuth((s) => s.clear);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const remove = async () => {
    setError(null);
    setBusy(true);
    try {
      await deleteAccount();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
      return;
    }
    // The server already removed this phone's push registration with the account.
    await clear();
    qc.clear();
    await clearCatalogCache();
    await startGuestSession().catch(() => {});
    router.replace('/');
  };

  return (
    <View style={narrowScreen}>
      <ScreenHeader title="حذف حساب" />
      <Page>
        <Card style={{ gap: space.md }}>
          <T variant="heading">این‌ها برای همیشه پاک می‌شوند</T>
          {REMOVED.map((line) => (
            <T key={line}>{line}</T>
          ))}
        </Card>
        <T color={colors.mute}>
          سابقه‌ی سفارش‌هایی که پرداخت کرده‌ای، همراه با نشانی تحویل همان سفارش، به‌عنوان سند مالی نزد فروشگاه می‌ماند.
        </T>
        {error && <Notice tone="error" text={error} />}
        <Button label="حذف همیشگی حساب" tone="danger" size="lg" loading={busy} onPress={remove} />
        <Button label="نگه داشتن حساب" size="lg" disabled={busy} onPress={() => (router.canGoBack() ? router.back() : router.replace('/profile'))} />
      </Page>
    </View>
  );
}
