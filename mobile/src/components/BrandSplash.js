import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Image, Platform, StyleSheet, useWindowDimensions } from 'react-native';
import { StatusBar } from 'expo-status-bar';

const BG = require('../../assets/splash/splash-bg.png');
const STARS_A = require('../../assets/splash/splash-stars-a.png');
const STARS_B = require('../../assets/splash/splash-stars-b.png');
const LOGO = require('../../assets/splash/logo.png');
const WORDMARK = require('../../assets/splash/wordmark.png');

// native driver tidak tersedia di web
const ND = Platform.OS !== 'web';
// splash tampil minimal selama ini supaya animasinya sempat terlihat
const MIN_MS = 2200;

const timing = (value, toValue, duration, extra = {}) =>
  Animated.timing(value, { toValue, duration, easing: Easing.inOut(Easing.sin), useNativeDriver: ND, ...extra });

// Layar pembuka beranimasi, melanjutkan splash bawaan (logo di atas latar biru)
export default function BrandSplash({ ready, onDone }) {
  const { width, height } = useWindowDimensions();
  // ukuran eksplisit: di web absoluteFill saja membuat gambar memakai ukuran aslinya
  const fill = { position: 'absolute', top: 0, left: 0, width, height };
  const logo = useRef(new Animated.Value(0)).current;
  const text = useRef(new Animated.Value(0)).current;
  const stars = useRef(new Animated.Value(0)).current;
  const twinkle = useRef(new Animated.Value(0)).current;
  const float = useRef(new Animated.Value(0)).current;
  const exit = useRef(new Animated.Value(1)).current;
  const [minDone, setMinDone] = useState(false);

  useEffect(() => {
    Animated.parallel([
      timing(stars, 1, 800),
      Animated.spring(logo, { toValue: 1, friction: 5, tension: 55, useNativeDriver: ND }),
      timing(text, 1, 600, { delay: 450, easing: Easing.out(Easing.cubic) }),
    ]).start();
    const loops = [
      Animated.loop(Animated.sequence([timing(twinkle, 1, 1100), timing(twinkle, 0, 1100)])),
      Animated.loop(Animated.sequence([timing(float, 1, 1400), timing(float, 0, 1400)])),
    ];
    loops.forEach((l) => l.start());
    const t = setTimeout(() => setMinDone(true), MIN_MS);
    return () => {
      clearTimeout(t);
      loops.forEach((l) => l.stop());
    };
  }, []);

  // keluar setelah sesi selesai dicek dan animasi masuk sudah tampil
  useEffect(() => {
    if (!ready || !minDone) return;
    Animated.timing(exit, { toValue: 0, duration: 450, easing: Easing.in(Easing.quad), useNativeDriver: ND })
      .start(({ finished }) => finished && onDone?.());
  }, [ready, minDone]);

  const logoSize = Math.min(width * 0.6, 300);
  const wordWidth = Math.min(width * 0.88, 440);

  return (
    <Animated.View
      accessibilityLabel="Xplore Bandung"
      style={[
        StyleSheet.absoluteFill,
        styles.root,
        { opacity: exit, transform: [{ scale: exit.interpolate({ inputRange: [0, 1], outputRange: [1.08, 1] }) }] },
      ]}
    >
      <StatusBar style="light" />
      <Image source={BG} style={fill} resizeMode="cover" />
      <Animated.Image
        source={STARS_A}
        resizeMode="cover"
        style={[fill, { opacity: Animated.multiply(stars, twinkle.interpolate({ inputRange: [0, 1], outputRange: [1, 0.3] })) }]}
      />
      <Animated.Image
        source={STARS_B}
        resizeMode="cover"
        style={[fill, { opacity: Animated.multiply(stars, twinkle.interpolate({ inputRange: [0, 1], outputRange: [0.3, 1] })) }]}
      />
      <Animated.Image
        source={LOGO}
        style={{
          width: logoSize,
          height: logoSize,
          opacity: logo.interpolate({ inputRange: [0, 0.6, 1], outputRange: [0, 1, 1], extrapolate: 'clamp' }),
          transform: [
            { translateY: float.interpolate({ inputRange: [0, 1], outputRange: [0, -8] }) },
            { scale: logo.interpolate({ inputRange: [0, 1], outputRange: [0.3, 1] }) },
          ],
        }}
      />
      <Animated.Image
        source={WORDMARK}
        resizeMode="contain"
        style={{
          width: wordWidth,
          height: wordWidth * 0.24,
          marginTop: 4,
          opacity: text,
          transform: [{ translateY: text.interpolate({ inputRange: [0, 1], outputRange: [24, 0] }) }],
        }}
      />
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  root: { backgroundColor: '#3A7BC8', alignItems: 'center', justifyContent: 'center', zIndex: 10 },
});
