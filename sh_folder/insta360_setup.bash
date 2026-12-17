# Source the host X5 overlay for standalone and combined launches.
source "$project_dir/build/insta360-install/local_setup.bash"
deps="$project_dir/build/insta360-deps/opt/ros/humble/lib"
if [[ -d "$deps" ]]; then
    export LD_LIBRARY_PATH="$deps:${LD_LIBRARY_PATH:-}"
fi
