# frozen_string_literal: true

# Sure AIO alpha overlay (family-sync-single-refresh): one page refresh per family sync, not one
# per account or provider sync inside it.
#
# Every account and provider sync completion broadcasts the family's sync toast, and the toast's
# Stimulus controller refreshes the page 500 ms later. A family sync fans out to one child sync per
# account, so a family with many accounts reloaded the page about once a second for the whole wave.
# While the family's own sync is pending or syncing, the toast is held; the family sync is marked
# complete before its post-sync broadcast, so that broadcast sends it once. A sync that runs on its
# own, with no family sync in flight, still refreshes as before, and every other broadcast (the
# accounts page's sync controls, each account page's refresh) is untouched.
module SureAioAlphaFamilySyncToast
  def broadcast_replace_to(*streamables, **rendering)
    return if rendering[:target] == "sync-toast" && family_sync_in_flight?

    super
  end

  private
    def family_sync_in_flight?
      syncs.incomplete.exists?
    end
end

Rails.application.config.to_prepare do
  Family.prepend(SureAioAlphaFamilySyncToast) unless Family < SureAioAlphaFamilySyncToast
end
