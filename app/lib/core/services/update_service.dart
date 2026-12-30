import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

/// Asset item in a GitHub release.
class ReleaseAsset {
  final String name;
  final String downloadUrl;
  final int size;
  final String abi;

  const ReleaseAsset({
    required this.name,
    required this.downloadUrl,
    required this.size,
    required this.abi,
  });

  factory ReleaseAsset.fromJson(Map<String, dynamic> json) {
    final name = (json['name'] as String?) ?? '';
    final url = (json['browser_download_url'] as String?) ?? '';
    final size = (json['size'] as num?)?.toInt() ?? 0;

    final lower = name.toLowerCase();
    String abi = 'universal';
    if (lower.contains('arm64-v8a') || lower.contains('arm64')) {
      abi = 'arm64-v8a';
    } else if (lower.contains('armeabi-v7a') || lower.contains('arm-v7a') || lower.contains('armv7')) {
      abi = 'armeabi-v7a';
    } else if (lower.contains('x86_64')) {
      abi = 'x86_64';
    }

    return ReleaseAsset(
      name: name,
      downloadUrl: url,
      size: size,
      abi: abi,
    );
  }

  String get formattedSize {
    if (size <= 0) return '';
    final mb = size / (1024 * 1024);
    return '${mb.toStringAsFixed(1)} MB';
  }
}

/// Metadata representation of a GitHub release.
class AppRelease {
  final String tagName;
  final String version;
  final String title;
  final String body;
  final DateTime? publishedAt;
  final List<ReleaseAsset> assets;

  const AppRelease({
    required this.tagName,
    required this.version,
    required this.title,
    required this.body,
    required this.publishedAt,
    required this.assets,
  });

  factory AppRelease.fromJson(Map<String, dynamic> json) {
    final tag = (json['tag_name'] as String?) ?? '';
    final ver = tag.replaceFirst(RegExp(r'^[vV]'), '');
    final name = (json['name'] as String?) ?? tag;
    final body = (json['body'] as String?) ?? '';
    final pubStr = json['published_at'] as String?;
    final pubDate = pubStr != null ? DateTime.tryParse(pubStr) : null;

    final rawAssets = json['assets'] as List<dynamic>? ?? [];
    final assets = rawAssets
        .whereType<Map<String, dynamic>>()
        .map(ReleaseAsset.fromJson)
        .where((a) => a.name.endsWith('.apk'))
        .toList();

    return AppRelease(
      tagName: tag,
      version: ver,
      title: name,
      body: body,
      publishedAt: pubDate,
      assets: assets,
    );
  }
}

/// Result of an update check.
class UpdateCheckResult {
  final bool hasUpdate;
  final AppRelease? release;
  final ReleaseAsset? targetAsset;
  final String? error;

  const UpdateCheckResult({
    required this.hasUpdate,
    this.release,
    this.targetAsset,
    this.error,
  });
}

/// Download progress update model.
class DownloadProgress {
  final int received;
  final int total;
  final bool isMirror;
  final String? statusMessage;

  const DownloadProgress({
    required this.received,
    required this.total,
    this.isMirror = false,
    this.statusMessage,
  });

  double get fraction => total > 0 ? (received / total).clamp(0.0, 1.0) : 0.0;
  int get percent => (fraction * 100).toInt();

  String get formattedProgress {
    final curMb = (received / (1024 * 1024)).toStringAsFixed(1);
    if (total > 0) {
      final totalMb = (total / (1024 * 1024)).toStringAsFixed(1);
      return '$curMb / $totalMb MB ($percent%)';
    }
    return '$curMb MB';
  }
}

/// Local update-state facade; release distribution remains disabled.
class UpdateService extends ChangeNotifier {
  static const String repoOwner = 'NinadHirani';
  static const String repoName = 'privchat';
  static const MethodChannel _sys = MethodChannel('privchat/system');

  bool get isChecking => false;

  bool get isDialogShowing => false;

  UpdateCheckResult? _lastResult;
  UpdateCheckResult? get lastResult => _lastResult;

  List<String>? _cachedAbis;

  /// Fetches device ABIs from Android native layer (e.g. arm64-v8a).
  Future<List<String>> getDeviceAbis() async {
    if (_cachedAbis != null) return _cachedAbis!;
    if (kIsWeb || !Platform.isAndroid) {
      _cachedAbis = ['arm64-v8a'];
      return _cachedAbis!;
    }

    try {
      final res = await _sys.invokeMethod<List<dynamic>>('getSupportedAbis');
      if (res != null && res.isNotEmpty) {
        _cachedAbis = res.map((e) => e.toString().toLowerCase()).toList();
        return _cachedAbis!;
      }
    } catch (_) {}

    // Fallback: 99% modern Android phones are arm64-v8a
    _cachedAbis = ['arm64-v8a', 'armeabi-v7a'];
    return _cachedAbis!;
  }

  /// Selects best APK asset matching the device architecture.
  ReleaseAsset? selectBestAsset(List<ReleaseAsset> assets, List<String> abis) {
    if (assets.isEmpty) return null;

    // 1. Try to find an asset matching the device ABIs in order of preference
    for (final abi in abis) {
      for (final a in assets) {
        if (a.abi == abi) return a;
        if (abi.contains('arm64') && a.name.toLowerCase().contains('arm64')) return a;
        if (abi.contains('v7') && (a.name.toLowerCase().contains('v7') || a.name.toLowerCase().contains('armeabi'))) return a;
        if (abi.contains('x86_64') && a.name.toLowerCase().contains('x86_64')) return a;
      }
    }

    // 2. Fall back to universal APK if available
    for (final a in assets) {
      if (a.abi == 'universal' || a.name.toLowerCase().contains('universal') || a.name == 'app-release.apk') {
        return a;
      }
    }

    // 3. Fall back to first available APK
    return assets.first;
  }

  /// Release distribution is disabled until signing and the update chain are reviewed.
  static const String releaseHold =
      'Updates are paused pending release verification. Use a local development build.';

  Future<UpdateCheckResult> check({bool silent = true}) async {
    const result = UpdateCheckResult(hasUpdate: false, error: releaseHold);
    _lastResult = result;
    notifyListeners();
    return result;
  }

  Future<File> downloadAsset({
    required ReleaseAsset asset,
    required void Function(DownloadProgress) onProgress,
  }) async {
    throw StateError(releaseHold);
  }

  Future<bool> installApk(File file) async => false;

  Future<void> checkOnLaunch(BuildContext context) async {
    // No network, download, or blocking dialog when starting an offline build.
  }

  Future<void> showUpdateDialog({
    required BuildContext context,
    required UpdateCheckResult result,
  }) async {
    // Never show a forced updater while distribution is on hold.
  }
}
