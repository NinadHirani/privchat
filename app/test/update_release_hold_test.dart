import 'dart:io';
import 'package:flutter_test/flutter_test.dart';
import 'package:privchat/core/services/update_service.dart';

void main() {
  test('offline release hold does not offer or install updates', () async {
    final service = UpdateService();
    addTearDown(service.dispose);
    final result = await service.check();
    expect(result.hasUpdate, isFalse);
    expect(result.error, UpdateService.releaseHold);
    const asset = ReleaseAsset(
      name: 'synthetic.apk',
      downloadUrl: 'https://example.invalid/synthetic.apk',
      size: 1,
      abi: 'universal',
    );
    await expectLater(
      service.downloadAsset(asset: asset, onProgress: (_) => fail('No download allowed')),
      throwsStateError,
    );
    expect(await service.installApk(File('synthetic.apk')), isFalse);
  });
}
