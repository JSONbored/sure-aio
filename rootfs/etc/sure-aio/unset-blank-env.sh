# shellcheck shell=sh
# Sourced by the web and worker services before Sure starts.
#
# Unraid passes a blank template field as an empty variable. Sure reads many settings
# with ENV.fetch(name, default) or ENV[name] || default, where an empty string
# replaces upstream's default (a blank URL becomes "", a blank day count becomes 0),
# so drop every empty variable and let upstream's own defaults apply. Ruby reads the
# environment exactly, including values that contain newlines.
for sure_aio_blank in $(ruby -e 'ENV.each { |name, value| puts name if value.empty? && name.match?(/\A[A-Za-z_][A-Za-z0-9_]*\z/) }'); do
	unset "${sure_aio_blank}"
done
unset sure_aio_blank
