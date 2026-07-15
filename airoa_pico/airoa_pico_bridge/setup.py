from setuptools import find_packages, setup


setup(
    name="airoa_pico_bridge",
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/airoa_pico_bridge"]),
        ("share/airoa_pico_bridge", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="yuan",
    maintainer_email="yuan@example.com",
    description="PICO TCP pose bridge compatible with YUBI collection topics.",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "pico_bridge_node = airoa_pico_bridge.pico_bridge_node:main",
            "pico_stream_check = airoa_pico_bridge.stream_check:main",
        ],
    },
)
