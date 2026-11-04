import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../providers/providers.dart';
import '../../router.dart';
import '../../widgets/async_value_view.dart';

class CompaniesScreen extends ConsumerWidget {
  const CompaniesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final page = ref.watch(companiesProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('S&P 500 Companies')),
      body: AsyncValueView(
        value: page,
        onRetry: () => ref.invalidate(companiesProvider),
        data: (p) => ListView(
          children: [
            for (final row in p.items)
              ListTile(
                title: Text(row.symbol),
                subtitle: Text(row.name),
                onTap: () => context.go(Routes.company(row.symbol)),
              ),
          ],
        ),
      ),
    );
  }
}
