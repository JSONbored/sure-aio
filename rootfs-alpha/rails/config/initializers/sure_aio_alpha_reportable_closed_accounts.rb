# Sure's reports count only draft and active accounts, so a closed (disabled) account's whole
# history drops out of every period: income, spending, budgets and the dashboard. The net-worth
# series already keeps a disabled account until the day before it was disabled
# (BalanceSheet::NetWorthSeriesBuilder#disabled_account_active_until_dates). Apply the same rule
# to the report SQL: a disabled account's entries dated before COALESCE(disabled_at,
# updated_at)::date count. pending_deletion accounts stay out.
#
# IncomeStatement::Totals and ::DailyExpenseTotals each run one query_sql that embeds the
# transactions scope's own SQL, so both account-status filters are rewritten there: the scope's
# "accounts"."status" (joined to "entries") and the outer a.status (joined to ae).
module SureAioAlphaReportableClosedAccounts
  SCOPE_VISIBLE = %q("accounts"."status" IN ('draft', 'active'))
  OUTER_VISIBLE = "a.status IN ('draft', 'active')"

  def self.condition(accounts, entries)
    "(#{accounts}.status IN ('draft', 'active') OR (#{accounts}.status = 'disabled' AND " \
      "#{entries}.date < COALESCE(#{accounts}.disabled_at, #{accounts}.updated_at)::date))"
  end

  def self.widen(sql)
    sql.gsub(SCOPE_VISIBLE, condition('"accounts"', '"entries"'))
      .gsub(OUTER_VISIBLE, condition("a", "ae"))
  end

  module Query
    private
      def query_sql
        SureAioAlphaReportableClosedAccounts.widen(super)
      end
  end

  # Upstream 0.7.8-alpha.4's Totals#currencies and #reportable_transactions (a budget's
  # transaction list, its search filter and the missing-rate check) build their own SQL from the
  # same scope and reportable_conditions_sql, outside query_sql. Widen both while they run, so
  # those lists hold the entries the totals count.
  module Listing
    WidenedScope = Struct.new(:to_sql)

    def currencies(include_invested: true)
      sure_aio_widened { super(include_invested: include_invested) }
    end

    def reportable_transactions
      sure_aio_widened { super() }
    end

    private
      def reportable_conditions_sql(table, **options)
        sql = super
        @sure_aio_widen_reportable ? SureAioAlphaReportableClosedAccounts.widen(sql) : sql
      end

      def sure_aio_widened
        scope = @transactions_scope
        @transactions_scope = WidenedScope.new(SureAioAlphaReportableClosedAccounts.widen(scope.to_sql))
        @sure_aio_widen_reportable = true
        yield
      ensure
        @transactions_scope = scope
        @sure_aio_widen_reportable = false
      end
  end
end

Rails.application.config.to_prepare do
  [IncomeStatement::Totals, IncomeStatement::DailyExpenseTotals].each do |klass|
    klass.prepend(SureAioAlphaReportableClosedAccounts::Query) unless klass < SureAioAlphaReportableClosedAccounts::Query
  end
  unless IncomeStatement::Totals < SureAioAlphaReportableClosedAccounts::Listing
    IncomeStatement::Totals.prepend(SureAioAlphaReportableClosedAccounts::Listing)
  end
  # Totals results are cached under Totals::CACHE_VERSION; a new version retires the totals
  # cached before closed accounts counted.
  unless IncomeStatement::Totals::CACHE_VERSION.to_s.end_with?("+closed-accounts")
    version = "#{IncomeStatement::Totals::CACHE_VERSION}+closed-accounts"
    IncomeStatement::Totals.send(:remove_const, :CACHE_VERSION)
    IncomeStatement::Totals.const_set(:CACHE_VERSION, version)
  end
end
