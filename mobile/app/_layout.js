import { useState } from 'react';
import { View } from 'react-native';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import BrandSplash from '../src/components/BrandSplash';
import { AuthProvider, useAuth } from '../src/lib/auth';

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <StatusBar style="dark" />
        <RootStack />
      </AuthProvider>
    </SafeAreaProvider>
  );
}

function RootStack() {
  const { isLoading } = useAuth();
  const [splashDone, setSplashDone] = useState(false);

  return (
    <View style={{ flex: 1 }}>
      {!isLoading && <AppStack />}
      {/* splash beranimasi menutupi layar sampai sesi selesai dicek */}
      {!splashDone && <BrandSplash ready={!isLoading} onDone={() => setSplashDone(true)} />}
    </View>
  );
}

function AppStack() {
  const { token } = useAuth();
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: 'transparent' } }}>
      {/* Layar yang butuh login */}
      <Stack.Protected guard={!!token}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="tempat/[id]" />
        <Stack.Screen name="rencana/baru" />
        <Stack.Screen name="rencana/[id]" />
      </Stack.Protected>
      {/* Layar untuk yang belum login */}
      <Stack.Protected guard={!token}>
        <Stack.Screen name="login" />
      </Stack.Protected>
    </Stack>
  );
}
