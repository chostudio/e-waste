const { getDefaultConfig } = require('expo/metro-config');

/** @type {import('expo/metro-config').MetroConfig} */
const config = getDefaultConfig(__dirname);

// The 3D model ships as a bundled GLB asset.
config.resolver.assetExts.push('glb');

module.exports = config;
