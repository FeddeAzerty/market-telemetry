import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/providers.dart';
import 'async_value_view.dart';

const wakeNoticeDelay = Duration(milliseconds: 1500);

class ServerGate extends ConsumerStatefulWidget {
  const ServerGate({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<ServerGate> createState() => _ServerGateState();
}

class _ServerGateState extends ConsumerState<ServerGate> {
  late final Timer _noticeTimer;
  bool _slow = false;

  @override
  void initState() {
    super.initState();
    _noticeTimer = Timer(wakeNoticeDelay, () => setState(() => _slow = true));
  }

  @override
  void dispose() {
    _noticeTimer.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ref
        .watch(serverStatusProvider)
        .when(
          skipLoadingOnRefresh: false,
          data: (status) => status.demoData ? _DemoFrame(child: widget.child) : widget.child,
          error: (error, _) => Scaffold(
            body: ErrorMessage(error: error, onRetry: () => ref.invalidate(serverStatusProvider)),
          ),
          loading: () => Scaffold(body: _slow ? const _WakingUp() : const SizedBox.shrink()),
        );
  }
}

class _WakingUp extends StatelessWidget {
  const _WakingUp();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(),
              const SizedBox(height: 24),
              Text(
                'Waking up the server',
                key: const Key('waking-up'),
                style: theme.textTheme.titleMedium,
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 8),
              Text(
                'This demo runs on free hosting that sleeps when nobody is using it. '
                'The first load can take up to a minute.',
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _DemoFrame extends StatelessWidget {
  const _DemoFrame({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Column(
      children: [
        Material(
          key: const Key('demo-banner'),
          color: scheme.secondaryContainer,
          child: SafeArea(
            bottom: false,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  Icon(Icons.science_outlined, size: 18, color: scheme.onSecondaryContainer),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'Demo data: prices are simulated, not real market data.',
                      style: TextStyle(color: scheme.onSecondaryContainer),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        Expanded(
          child: MediaQuery.removePadding(context: context, removeTop: true, child: child),
        ),
      ],
    );
  }
}
