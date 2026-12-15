fn main() -> Result<(), Box<dyn std::error::Error>> {
    let proto_directory = "../sangam-io/proto";
    prost_build::Config::new().compile_protos(
        &["../sangam-io/proto/sangamio.proto"],
        &[proto_directory],
    )?;
    println!("cargo:rerun-if-changed=../sangam-io/proto/sangamio.proto");
    Ok(())
}
