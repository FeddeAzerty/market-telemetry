import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'screens/companies/companies_screen.dart';
import 'screens/company_detail/company_detail_screen.dart';
import 'screens/dashboard/dashboard_screen.dart';
import 'screens/not_found_screen.dart';
import 'widgets/app_shell.dart';

abstract final class Routes {
  static const dashboard = '/';
  static const companies = '/companies';

  static String company(String symbol) => '/companies/${Uri.encodeComponent(symbol)}';
}

final routerProvider = Provider<GoRouter>((ref) {
  final router = GoRouter(
    initialLocation: Routes.dashboard,
    errorBuilder: (context, state) => const NotFoundScreen(),
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(path: Routes.dashboard, builder: (context, state) => const DashboardScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: Routes.companies,
                builder: (context, state) => const CompaniesScreen(),
                routes: [
                  GoRoute(
                    path: ':symbol',
                    builder: (context, state) =>
                        CompanyDetailScreen(symbol: state.pathParameters['symbol']!.toUpperCase()),
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});
